#!/usr/bin/env python3
"""S3.5 checks of dependency-driven injected flows (FIX-020; docs/s3-workload.md section 5.3).

    python3 SimAI-exp/tests/s3/dag.py <out dir> [d2] [d3] [d4] [errors]

D1 (old format unchanged) is covered by tests/regress/determinism.py --compare, tests/s2/net.py and cc.py, and
tests/s3/platform.py l1 --compare (none of them uses the new format).
D2: a chain, a fan-in, a fan-out, a release time and barriers (size 0, src == dst: no traffic, completes when it
    would start): each dependent flow starts exactly at max(start_s, latest dependency's completion + delay)
    (fct.txt: start = QP start, completion = start + fct).
D3: a random DAG of 3,000 flows over 128 GPUs: same results (sorted fct) with 1 and 8 threads and on a rerun.
D4: a DAG next to a collective workload: both finish; each injected flow's sport is the one its file position
    predicts (10000 + k for the k-th flow of a pair, 16 bits), which analysis scripts use to find flows in fct.txt;
    collective flows that wrap onto injected flows' sports skip them and the run finishes; when injected flows
    take all 65536 sports of a pair, a collective flow on that pair is refused with an error.
errors: a dependency on a later flow, and an id that is not the line index, are refused.
"""
import collections
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import simlib  # noqa: E402

TOPO = ROOT / "SimAI-exp/topo/s1/T-RO51_128g"
check = simlib.Checks()


def dag_text(flows):
    """flows: dicts with src, dst, size, start_ns, deps (list), delay_ns, pg (default 3)."""
    rows = [f"DAG {len(flows)}"]
    for i, f in enumerate(flows):
        deps = f.get("deps", [])
        rows.append(f"{i} {f['src']} {f['dst']} {f.get('pg', 3)} 100 {f['size']} {f.get('start_ns', 0) / 1e9:.9f} "
                    f"{len(deps)} {' '.join(map(str, deps))} {f.get('delay_ns', 0)}".replace("  ", " "))
    return "\n".join(rows) + "\n"


def sports(flows):
    """sport of each injected flow from its file position (FIX-014/020: per pair from 10000, 16 bits); None for
    barriers, which take no port."""
    count = collections.Counter()
    res = []
    for f in flows:
        if f["size"] == 0:
            res.append(None)
            continue
        res.append((10000 + count[(f["src"], f["dst"])]) % 65536)
        count[(f["src"], f["dst"])] += 1
    return res


def by_flow(r, flows):
    """fct rows of the injected flows, indexed like flows."""
    rows = {(x["src"], x["dst"], x["sport"]): x for x in r["fct"]}
    return [rows.get((f["src"], f["dst"], sp)) if sp is not None else {} for f, sp in zip(flows, sports(flows))]


def d2(out):
    mb = 1 << 20
    flows = [dict(src=0, dst=8, size=mb, start_ns=1000),                                   # 0
             dict(src=8, dst=16, size=mb, deps=[0], delay_ns=5000),                         # 1 chain
             dict(src=16, dst=24, size=4 * mb, start_ns=0),                                 # 2
             dict(src=24, dst=0, size=mb, deps=[1, 2], delay_ns=777),                       # 3 fan-in
             dict(src=1, dst=9, size=mb, deps=[0], delay_ns=0),                             # 4 fan-out
             dict(src=2, dst=10, size=mb, deps=[0], delay_ns=123),                          # 5 fan-out
             dict(src=3, dst=11, size=mb, start_ns=2_000_000, deps=[0], delay_ns=10),       # 6 release time wins
             dict(src=8, dst=16, size=mb, deps=[3, 4, 5], delay_ns=1),                      # 7 same pair as 1
             dict(src=24, dst=24, size=0, deps=[0, 2], delay_ns=3000),                      # 8 barrier, fan-in
             dict(src=24, dst=32, size=mb, deps=[8]),                                       # 9
             dict(src=24, dst=40, size=mb, deps=[8], delay_ns=50),                          # 10
             dict(src=5, dst=5, size=0, start_ns=300_000),                                  # 11 timer barrier
             dict(src=5, dst=13, size=mb, deps=[11], delay_ns=7)]                           # 12
    r = simlib.run(TOPO, dag_text(flows), out / "d2", cc="hpcc", timeout=600)
    rows = by_flow(r, flows)
    real = [f for f in flows if f["size"]]
    check("D2 finished, every flow found by its predicted sport", simlib.finished(r, len(real))
          and all(x is not None for x in rows), f"{len(r['fct'])} flows")
    if any(x is None for x in rows):
        return
    end = []
    for i, f in enumerate(flows):    # a barrier ends when it fires: max(start, latest dependency + delay)
        if f["size"]:
            end.append(rows[i]["start"] + rows[i]["fct"])
        else:
            end.append(max(f.get("start_ns", 0), max((end[d] for d in f.get("deps", [])), default=0) + f.get("delay_ns", 0)))
    for i, f in enumerate(flows):
        if not f.get("deps") or not f["size"]:
            continue
        want = max(f.get("start_ns", 0), max(end[d] for d in f["deps"]) + f.get("delay_ns", 0))
        check(f"D2 flow {i} (deps {f['deps']}, delay {f.get('delay_ns', 0)} ns) starts at {want} ns", rows[i]["start"] == want,
              f"started {rows[i]['start']} ns")


def random_dag(n, seed):
    rng = random.Random(seed)
    flows = []
    for i in range(n):
        a, b = rng.sample(range(128), 2)
        f = dict(src=a, dst=b, size=rng.choice([4096, 65536, 1 << 20]), start_ns=rng.randrange(200_000))
        if i >= 10 and rng.random() < 0.7:
            f["deps"] = sorted(rng.sample(range(i), rng.randint(1, 3)))
            f["delay_ns"] = rng.randrange(5000)
            f["start_ns"] = 0
        flows.append(f)
    return flows


def d3(out):
    flows = random_dag(3000, 7)
    text = dag_text(flows)
    hashes = {}
    for name, threads in (("t1", 1), ("t8", 8), ("t8b", 8)):
        r = simlib.run(TOPO, text, out / f"d3_{name}", cc="dcqcn", threads=threads, timeout=1200)
        check(f"D3 random DAG ({len(flows)} flows) finished with {threads} threads", simlib.finished(r, len(flows)),
              f"{r['wall']:.1f} s, end {r['meta'].get('end_ns')} ns")
        hashes[name] = simlib.content_hash(r["dir"])
    check("D3 same results with 1 and 8 threads and on a rerun", len(set(hashes.values())) == 1, str(hashes))


def d4(out):
    # an All-to-All over EP 8 (TP 8 header: same local index on 8 servers) plus a DAG that crosses it
    wl = out / "d4_workload.txt"
    wl.write_text("HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: 8 ep: 8 pp: 1 vpp: 1 ga: 1 all_gpus: 128 "
                  "checkpoints: 0 checkpoint_initiates: 0 pp_comm: 0\n1\nop -1 50000 ALLTOALL_EP 16777216 1 NONE 0 1 NONE 0 100\n")
    flows = random_dag(2000, 11)
    r = simlib.run(TOPO, dag_text(flows), out / "d4", cc="hpcc", workload=wl, timeout=1200)
    rows = by_flow(r, flows)
    check("D4 DAG beside a collective workload: both finish", r["rc"] == 0 and r["meta"].get("status") == "finished"
          and len(r["fct"]) == len(flows) + 896, f"{len(r['fct'])} flows ({len(flows)} injected + 896 collective)")
    check("D4 every injected flow has the sport its file position predicts", all(rows),
          f"{sum(1 for x in rows if x is None)} not found")
    # 65000 injected flows 0 -> 8 leave 536 free sports (9464-9999 after the wrap); 600 All-to-All ops make the
    # collective flows 0 -> 8 wrap onto the injected flows' sports, which they must skip
    many = [dict(src=0, dst=8, size=4096, start_ns=i * 100) for i in range(65000)]
    wl2 = out / "d4_wrap_workload.txt"
    ops = 600
    wl2.write_text("HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: 8 ep: 2 pp: 1 vpp: 1 ga: 1 all_gpus: 128 "
                   f"checkpoints: 0 checkpoint_initiates: 0 pp_comm: 0\n{ops}\n"
                   + "".join(f"op{k} -1 {10000000 if k == 0 else 1} ALLTOALL_EP 65536 1 NONE 0 1 NONE 0 100\n" for k in range(ops)))
    r = simlib.run(TOPO, dag_text(many), out / "d4_wrap", cc="hpcc", workload=wl2, settings={"MON_END": 100000}, timeout=1200)
    check("D4 collective flows whose sport wraps onto injected flows skip them, the run finishes",
          r["rc"] == 0 and r["meta"].get("status") == "finished" and len(r["fct"]) == 65000 + ops * 128,
          f"status {r['meta'].get('status')}, {len(r['fct'])} of {65000 + ops * 128} flows")
    full = [dict(src=0, dst=8, size=4096, start_ns=i * 100) for i in range(65536)]
    wl3 = out / "d4_full_workload.txt"
    wl3.write_text("HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: 8 ep: 2 pp: 1 vpp: 1 ga: 1 all_gpus: 128 "
                   "checkpoints: 0 checkpoint_initiates: 0 pp_comm: 0\n1\nop -1 10000000 ALLTOALL_EP 65536 1 NONE 0 1 NONE 0 100\n")
    r = simlib.run(TOPO, dag_text(full), out / "d4_full", cc="hpcc", workload=wl3, settings={"MON_END": 20000}, timeout=600)
    check("D4 a pair whose 65536 sports are all taken by injected flows is refused when a collective needs one",
          r["rc"] != 0 and "no free sport" in r["log"])


def errors(out):
    bad = "DAG 2\n0 0 8 3 100 4096 0 0 0\n1 8 16 3 100 4096 0 1 1 0\n"
    r = simlib.run(TOPO, bad, out / "err_dep", cc="hpcc", timeout=120)
    check("errors: a dependency on a later (or the same) flow is refused", r["rc"] != 0 and "not an earlier flow" in r["log"])
    bad = "DAG 2\n0 0 8 3 100 4096 0 0 0\n5 8 16 3 100 4096 0 1 0 0\n"
    r = simlib.run(TOPO, bad, out / "err_id", cc="hpcc", timeout=120)
    check("errors: an id other than the line index is refused", r["rc"] != 0 and "ids must be the line index" in r["log"])


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=False)
    tests = sys.argv[2:] or ["d2", "d3", "d4", "errors"]
    for t, fn in (("d2", d2), ("d3", d3), ("d4", d4), ("errors", errors)):
        if t in tests:
            fn(out)
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
