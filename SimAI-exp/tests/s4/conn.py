#!/usr/bin/env python3
"""S4.1 persistent connections (FIX-025, docs/s4-baselines.md sections 3-5).

    python3 SimAI-exp/tests/s4/conn.py <out dir> [k1] [k2] [k3] [k4] [--sim BIN] [--save-k1 ref.txt]

K1  injected flows unchanged: FLOW_FILE-only runs (incast per CC, permutation on T-ToR, a DAG) give the content
    hashes of k1-ref.txt. FIX-025 left them unchanged (checked against the build before it); FIX-031 (NIC token
    bucket) changed incast15_* and perm_tor_hpcc on purpose, so the file was saved again after FIX-031 (with
    NIC_TOKEN_BUCKET 0, i.e. SIMAI_SET=NIC_TOKEN_BUCKET=0, the hashes from before FIX-031 still hold)
K2  one connection per (communicator, channel, pair): a single DP ReduceScatter (352 MiB, 16 ranks) on
    T-RO51_128g and T-ToR_128g, DCQCN, SEED 1-3. Every flow finishes; every pair uses one sport per channel;
    on each QP the messages complete in the order they were posted; T-ToR / T-RO51 is close to the slowdown
    predicted from the realized ECMP collision (most connections on one ToR uplink, read from the port bytes)
K3  communicators kept apart: an EP All-to-All and a DP AllReduce over the same pairs use disjoint sports
K4  thread count: the T-ToR ReduceScatter with 1 and 8 threads gives the same content

Every simulation runs under a hard memory cap with swap disabled (tests/simlib.py).
"""
import argparse
import collections
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import simlib  # noqa: E402

TOPO = ROOT / "SimAI-exp/topo/s1"
HERE = Path(__file__).resolve().parent
RS_SIZE = 352 * 2**20
MIB = 2**20
check = simlib.Checks()


def workload(path, lines, tp=8, ep=1, gpus=128):
    path.write_text(f"HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: {tp} ep: {ep} pp: 1 vpp: 1 ga: 1 "
                    f"all_gpus: {gpus} checkpoints: 0 checkpoint_initiates: 0 pp_comm: 0\n{len(lines)}\n"
                    + "".join(l + "\n" for l in lines))


# ---- K1
def k1_cases():
    """name -> (topo, flows or FLOW_FILE text, cc)."""
    cases = {}
    for cc in simlib.CCS:
        cases[f"incast15_{cc}"] = ("T-RO51_128g", [(8 * i, 0, 16 * MIB, 0) for i in range(1, 16)], cc)
    perm = [(g, (g + 8) % 128, 8 * MIB, 0) for g in range(128)]
    cases["perm_tor_hpcc"] = ("T-ToR_128g", perm, "hpcc")
    dag = ["DAG 6", "0 0 8 3 100 4194304 0 0 0", "1 8 16 3 100 4194304 0 1 0 1000",
           "2 16 16 3 100 0 0 1 1 0", "3 16 24 3 100 2097152 0 1 2 500", "4 24 0 3 100 1048576 0.00001 0 0",
           "5 0 24 3 100 1048576 0 2 3 4 0"]
    cases["dag_dcqcn"] = ("T-RO51_128g", "\n".join(dag) + "\n", "dcqcn")
    return cases


def k1(out, sim, save):
    cases = k1_cases()

    def one(item):
        name, (topo, flows, cc) = item
        r = simlib.run(TOPO / topo, flows, out / "k1" / name, cc=cc, settings={"SEED": 1}, sim=sim)
        ok = r["rc"] == 0 and r["meta"].get("status") == "finished" and not r["dropped"]
        return name, simlib.content_hash(r["dir"]) if ok else "failed"
    with ThreadPoolExecutor(3) as ex:
        hashes = dict(ex.map(one, sorted(cases.items())))
    if save:
        Path(save).write_text("".join(f"{k} {v}\n" for k, v in sorted(hashes.items())))
        print(f"saved {save}")
        return
    ref = dict(l.split() for l in (HERE / "k1-ref.txt").read_text().splitlines())
    for k, v in sorted(hashes.items()):
        check(f"K1 {k}: same content as before FIX-025", v == ref.get(k), f"{v} vs {ref.get(k)}")


# ---- K2 / K4
def run_rs(out, topo, seed, threads=8, sim=None):
    d = Path(out)
    d.mkdir(parents=True)
    workload(d / "workload.txt", [f"op -1 1 NONE 0 1 NONE 0 1 REDUCESCATTER {RS_SIZE} 100"])
    return simlib.run(TOPO / topo, [], d / "run", cc="dcqcn", workload=d / "workload.txt", threads=threads,
                      settings={"SEED": seed}, timeout=1800, sim=sim)


def span(r):
    return (max(f["start"] + f["fct"] for f in r["fct"]) - min(f["start"] for f in r["fct"])) / 1e3


def in_order(r):
    """(pairs, sports per pair, QPs whose messages did not complete in the order they were posted)."""
    by_pair, by_qp = collections.defaultdict(set), collections.defaultdict(list)
    for f in r["fct"]:
        by_pair[(f["src"], f["dst"])].add(f["sport"])
        by_qp[(f["src"], f["dst"], f["sport"])].append((f["start"], f["start"] + f["fct"]))
    bad = sum(1 for v in by_qp.values() if [e for _, e in sorted(v)] != sorted(e for _, e in v))
    return by_pair, bad


def uplink_load(r, topo):
    """Most cross-rack connections on one ToR uplink: bytes on each ToR->spine port / bytes of one connection."""
    t = simlib.Topo(TOPO / topo)
    ports, pb = simlib.ports(r["dir"]), simlib.port_bytes(r["dir"])
    conn_bytes = RS_SIZE / 16 * 15
    tors = {x for x in t.switches if any(t.type[y] == 0 for y, _, _ in t.adj[x])}
    loads = [pb.get(k, 0) / conn_bytes for k, (peer, _, _) in ports.items() if k[0] in tors and peer not in tors
             and t.type.get(peer) == 1]
    return max(loads)


def k2(out, sim):
    jobs = [(topo, s) for s in (1, 2, 3) for topo in ("T-RO51_128g", "T-ToR_128g")]
    with ThreadPoolExecutor(2) as ex:
        res = dict(zip(jobs, ex.map(lambda j: run_rs(out / "k2" / f"{j[0]}_s{j[1]}", j[0], j[1], sim=sim), jobs)))
    for (topo, s), r in res.items():
        if not check(f"K2 {topo} SEED {s}: finished, 1920 messages", simlib.finished(r, 1920)):
            continue
        pairs, bad = in_order(r)
        check(f"K2 {topo} SEED {s}: one sport per pair (one channel), messages complete in post order",
              all(len(v) == 1 for v in pairs.values()) and bad == 0,
              f"{len(pairs)} pairs, sports per pair {sorted({len(v) for v in pairs.values()})}, {bad} QPs out of order")
    for s in (1, 2, 3):
        a, b = res[("T-RO51_128g", s)], res[("T-ToR_128g", s)]
        if not (a["fct"] and b["fct"]):
            continue
        ratio, load = span(b) / span(a), uplink_load(b, "T-ToR_128g")
        check(f"K2 SEED {s}: T-ToR / T-RO51 close to the realized collision", 0.8 * load <= ratio <= 1.25 * load,
              f"{span(b):.0f} / {span(a):.0f} us = {ratio:.2f}, most connections on one uplink {load:.2f}")


def k3(out, sim):
    """TP 8, EP 8 (EP group = same local index on 8 servers) and DP over the same pairs."""
    res = {}
    for name, lines in (("a2a", ["op -1 1 ALLTOALL_EP 67108864 1 NONE 0 1 NONE 0 100"]),
                        ("ar", ["op -1 1 NONE 0 1 NONE 0 1 ALLREDUCE 67108864 100"]),
                        ("both", ["op -1 1 ALLTOALL_EP 67108864 1 NONE 0 1 ALLREDUCE 67108864 100"])):
        d = out / "k3" / name
        d.mkdir(parents=True)
        workload(d / "workload.txt", lines, ep=8)
        res[name] = simlib.run(TOPO / "T-RO51_128g", [], d / "run", cc="hpcc", workload=d / "workload.txt",
                               settings={"SEED": 1}, sim=sim)
    sp = {k: in_order(r)[0] for k, r in res.items()}
    common = set(sp["a2a"]) & set(sp["ar"])
    ok = all(r["rc"] == 0 and r["meta"].get("status") == "finished" for r in res.values()) and common and all(
        len(sp["both"][p]) == len(sp["a2a"][p]) + len(sp["ar"][p]) for p in common)
    check("K3 EP All-to-All and DP AllReduce on the same pairs use separate connections", ok,
          f"{len(common)} common pairs; sports per pair a2a {sorted({len(sp['a2a'][p]) for p in common})}, "
          f"ar {sorted({len(sp['ar'][p]) for p in common})}, both {sorted({len(sp['both'][p]) for p in common})}")


def k4(out, sim):
    h = {}
    for th in (1, 8):
        r = run_rs(out / "k4" / f"t{th}", "T-ToR_128g", 1, threads=th, sim=sim)
        h[th] = simlib.content_hash(r["dir"]) if simlib.finished(r, 1920) else "failed"
    check("K4 T-ToR ReduceScatter: 1 and 8 threads give the same content", h[1] == h[8] != "failed", str(h))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("parts", nargs="*", default=["k1", "k2", "k3", "k4"])
    ap.add_argument("--sim")
    ap.add_argument("--save-k1")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    for p in a.parts:
        {"k1": lambda: k1(out, a.sim, a.save_k1), "k2": lambda: k2(out, a.sim), "k3": lambda: k3(out, a.sim),
         "k4": lambda: k4(out, a.sim)}[p]()
    if not a.save_k1:
        return check.summary()


if __name__ == "__main__":
    sys.exit(main())
