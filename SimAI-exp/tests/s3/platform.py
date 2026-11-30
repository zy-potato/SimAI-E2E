#!/usr/bin/env python3
"""S3.2 workload capability checks on ns-3 (docs/s3-workload.md section 5.1).

    python3 SimAI-exp/tests/s3/platform.py <out dir> [l1] [l2] [l3] [l4] [l5] [l6] [--save ref.txt | --compare ref.txt]

L1: one collective per run on T-RO51_128g (HPCC), every GPU passing S bytes. Group membership follows SimCCL's
MockNcclGroup (v2.30) with PP = 1: TP groups are consecutive ranks; an EP group takes the same local index from
EP consecutive TP groups (consecutive ranks when TP = 1); a DP_EP group takes TP groups i, i+EP, i+2EP, ...
Checks: every flow stays inside the sender's group; an All-to-All sender reaches every other member, a ring
(AllGather/ReduceScatter) member both sends and receives; each sender's bytes are (n-1)/n * S (All-to-All sends S/n
to each peer; a ring passes (n-1) blocks of S/n to its next rank).
L2: AllReduce, AllGather, ReduceScatter on TP (NVLink) and DP (network) groups; the bytes each sender passes are
reported against the ring (2(n-1)/n * S for AllReduce) and checked to stay inside the group.
L3: a pp: 2 workload, to record that PP is not simulated and the DP group spans all_gpus / TP (F5).
L4: all_gpus smaller than the topology: the job runs on the first all_gpus GPUs (FIX-021; before, F6).
L5: FLOW_FILE at 1e4, 1e5, 1e6 flows (memory, wall time); more than 65536 flows between one pair is refused. (The
16-bit sport wrap of collective flows onto injected ones, found here, is tested in tests/s3/dag.py d4, FIX-020.)
L6: compute-only layers end at the sum of their compute times; a weight-gradient collective overlaps the next
layer's backward compute.
--save/--compare keep one content hash per case, to show that a platform change leaves a case unchanged.
"""
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import simlib  # noqa: E402

TOPO = ROOT / "SimAI-exp/topo/s1/T-RO51_128g"
GPUS = 128
S = 16 * 1024 * 1024
check = simlib.Checks()

# (name, tp, ep, op, slot): slot "fwd"/"ig" is the forward/input-gradient column (EP ops), "wg" the weight-gradient
# column (DP ops)
L1 = [("a2a_tp8_ep8", 8, 8, "ALLTOALL_EP", "fwd"), ("a2a_tp8_ep16", 8, 16, "ALLTOALL_EP", "fwd"),
      ("ag_dpep_tp8_ep8", 8, 8, "ALLGATHER_DP_EP", "wg"), ("rs_dpep_tp8_ep4", 8, 4, "REDUCESCATTER_DP_EP", "wg"),
      ("a2a_tp1_ep8", 1, 8, "ALLTOALL_EP", "fwd"), ("a2a_tp1_ep16", 1, 16, "ALLTOALL_EP", "fwd"),
      ("a2a_tp1_ep64", 1, 64, "ALLTOALL_EP", "fwd"), ("ag_dpep_tp1_ep8", 1, 8, "ALLGATHER_DP_EP", "wg"),
      ("rs_dpep_tp1_ep16", 1, 16, "REDUCESCATTER_DP_EP", "wg"), ("a2a_ig_tp1_ep16", 1, 16, "ALLTOALL_EP", "ig"),
      ("a2a_ig_tp8_ep8", 8, 8, "ALLTOALL_EP", "ig")]
# A TP collective with TP = 1 is a group of one: no flow, and the run must not hang.
L1_EMPTY = [("ar_tp_tp1", 1, 8, "ALLREDUCE", "fwd"), ("ag_tp_tp1", 1, 8, "ALLGATHER", "ig")]


def workload(path, tp, ep, op, slot, size=S):
    fwd, ig, wg = (f"{op} {size}" if slot == x else "NONE 0" for x in ("fwd", "ig", "wg"))
    path.write_text(f"HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: {tp} ep: {ep} pp: 1 vpp: 1 ga: 1 "
                    f"all_gpus: {GPUS} checkpoints: 0 checkpoint_initiates: 0 pp_comm: 0\n1\n"
                    f"op -1 1 {fwd} 1 {ig} 1 {wg} 100\n")


def group_of(g, tp, ep, kind):
    """Ranks of g's TP, DP, EP or DP_EP group (MockNcclGroup v2.30 with PP = 1)."""
    tpi, k = divmod(g, tp)
    if kind == "TP":
        return {tpi * tp + j for j in range(tp)}
    if kind == "DP":
        return {k + j * tp for j in range(GPUS // tp)}
    if kind == "EP":
        base = tpi // ep * ep
        return {(base + l) * tp + k for l in range(ep)}
    dpep = GPUS // tp // ep
    return {(tpi % ep + m * ep) * tp + k for m in range(dpep)}


def l1(out, hashes):
    for name, tp, ep, op, slot in L1:
        d = out / name
        d.mkdir(parents=True)
        workload(d / "workload.txt", tp, ep, op, slot)
        r = simlib.run(TOPO, [], d / "run", cc="hpcc", workload=d / "workload.txt", timeout=1200)
        hashes[name] = simlib.content_hash(r["dir"]) if r["rc"] == 0 else "failed"
        kind = "DP_EP" if op.endswith("_DP_EP") else "EP"
        sent = collections.Counter()
        peers = collections.defaultdict(set)
        recv = set()
        for f in r["fct"]:
            sent[f["src"]] += f["size"]
            peers[f["src"]].add(f["dst"])
            recv.add(f["dst"])
        n = len(group_of(0, tp, ep, kind))
        want = (n - 1) * S // n
        outside = sum(1 for f in r["fct"] if f["dst"] not in group_of(f["src"], tp, ep, kind))
        if op.startswith("ALLTOALL"):
            missing = sum(1 for g in range(GPUS) if peers[g] != group_of(g, tp, ep, kind) - {g})
        else:
            missing = sum(1 for g in range(GPUS) if not peers[g] or g not in recv)
        bad_bytes = sum(1 for g in range(GPUS) if sent[g] != want)
        end = max((f["start"] + f["fct"] for f in r["fct"]), default=0)
        check(f"L1 {name} finished", r["rc"] == 0 and r["meta"].get("status") == "finished",
              f"{r['wall']:.1f} s, {r['rss_kb'] // 1024} MB")
        check(f"L1 {name} group n={n}: flows inside groups, every member takes part", r["fct"] and not outside and not missing,
              f"{len(r['fct'])} flows, {outside} outside group, {missing} members with missing peers")
        check(f"L1 {name} bytes per sender = (n-1)/n*S = {want}", r["fct"] and not bad_bytes,
              f"{bad_bytes} senders differ; GPU 0 sent {sent[0]}; end {end} ns")


def l1_empty(out, hashes):
    for name, tp, ep, op, slot in L1_EMPTY:
        d = out / name
        d.mkdir(parents=True)
        workload(d / "workload.txt", tp, ep, op, slot)
        r = simlib.run(TOPO, [], d / "run", cc="hpcc", workload=d / "workload.txt", timeout=600)
        hashes[name] = simlib.content_hash(r["dir"]) if r["rc"] == 0 else "failed"
        check(f"L1 {name}: finished with no flow", r["rc"] == 0 and r["meta"].get("status") == "finished"
              and not r["fct"], f"{len(r['fct'])} flows")


def run_one(out, name, tp, lines, ep=1, pp=1, pp_comm=0, all_gpus=GPUS, timeout=1200):
    """Run a workload of raw layer lines; returns the simlib result."""
    d = out / name
    d.mkdir(parents=True)
    (d / "workload.txt").write_text(
        f"HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: {tp} ep: {ep} pp: {pp} vpp: 1 ga: 1 "
        f"all_gpus: {all_gpus} checkpoints: 0 checkpoint_initiates: 0 pp_comm: {pp_comm}\n{len(lines)}\n"
        + "".join(l + "\n" for l in lines))
    return simlib.run(TOPO, [], d / "run", cc="hpcc", workload=d / "workload.txt", timeout=timeout)


def traffic(r):
    sent, peers, recv = collections.Counter(), collections.defaultdict(set), set()
    for f in r["fct"]:
        sent[f["src"]] += f["size"]
        peers[f["src"]].add(f["dst"])
        recv.add(f["dst"])
    return sent, peers, recv


def ok_run(r):
    return r["rc"] == 0 and r["meta"].get("status") == "finished"


# (name, tp, op, column, group): TP ops sit in the forward column, DP ops in the weight-gradient column
L2 = [("ar_tp8", 8, "ALLREDUCE", "fwd", "TP"), ("ag_tp8", 8, "ALLGATHER", "fwd", "TP"),
      ("rs_tp8", 8, "REDUCESCATTER", "fwd", "TP"), ("ar_dp_tp8", 8, "ALLREDUCE", "wg", "DP"),
      ("ag_dp_tp8", 8, "ALLGATHER", "wg", "DP"), ("rs_dp_tp8", 8, "REDUCESCATTER", "wg", "DP"),
      ("ar_dp_tp1", 1, "ALLREDUCE", "wg", "DP")]


def l2(out, hashes):
    size = 64 * 1024 * 1024
    for name, tp, op, col, kind in L2:
        fwd, wg = (f"{op} {size}" if col == c else "NONE 0" for c in ("fwd", "wg"))
        r = run_one(out, name, tp, [f"op -1 1 {fwd} 1 NONE 0 1 {wg} 100"])
        hashes[name] = simlib.content_hash(r["dir"]) if r["rc"] == 0 else "failed"
        sent, peers, recv = traffic(r)
        n = len(group_of(0, tp, 1, kind))
        outside = sum(1 for f in r["fct"] if f["dst"] not in group_of(f["src"], tp, 1, kind))
        idle = sum(1 for g in range(GPUS) if not peers[g] or g not in recv)
        ring = (2 if op == "ALLREDUCE" else 1) * (n - 1) * size // n
        ratio = sorted({round(sent[g] / ring, 4) for g in range(GPUS)})
        check(f"L2 {name} finished", ok_run(r), f"{r['wall']:.1f} s, {r['rss_kb'] // 1024} MB, end {r['meta'].get('end_ns')} ns")
        check(f"L2 {name} {kind} group n={n}: flows inside groups, every member takes part", r["fct"] and not outside and not idle,
              f"{len(r['fct'])} flows, {outside} outside, {idle} idle")
        check(f"L2 {name} bytes per sender / ring theory", ratio == [1.0], f"ratios {ratio[:5]}, ring {ring}")


def l3(out, hashes):
    size = 16 * 1024 * 1024
    # header as AICB writes it for PP = 2
    r = run_one(out, "pp2_ar_dp", 8, [f"op -1 1 NONE 0 1 NONE 0 1 ALLREDUCE {size} 100"], pp=2, pp_comm=8388608)
    hashes["pp2_ar_dp"] = simlib.content_hash(r["dir"]) if r["rc"] == 0 else "failed"
    sent, peers, recv = traffic(r)
    dp_real, dp_seen = GPUS // 8 // 2, len(group_of(0, 8, 1, "DP"))
    outside = sum(1 for f in r["fct"] if f["dst"] not in group_of(f["src"], 8, 1, "DP"))
    check("L3 pp: 2 finished", ok_run(r))
    check(f"L3 pp: 2 is not simulated: DP group spans all_gpus/TP = {dp_seen} (a real PP=2 job has DP {dp_real}), "
          "no other traffic", r["fct"] and not outside, f"{len(r['fct'])} flows, {outside} outside the {dp_seen}-GPU DP groups")


def l4(out, hashes):
    size = 16 * 1024 * 1024
    r = run_one(out, "allgpus64", 8, [f"op -1 1 NONE 0 1 NONE 0 1 ALLREDUCE {size} 100"], all_gpus=64)
    hashes["allgpus64"] = simlib.content_hash(r["dir"]) if r["rc"] == 0 else "failed"
    sent, peers, recv = traffic(r)
    check("L4 all_gpus 64 on a 128-GPU topology finished", ok_run(r))
    # before FIX-021 all 128 GPUs ran the job and the DP groups spanned 16 servers (F6)
    dp64 = lambda g: {g % 8 + 8 * j for j in range(8)}
    check("L4 the job runs on GPUs 0-63 only, DP groups of 8 servers (FIX-021)",
          set(sent) == set(range(64)) and all(peers[g] <= dp64(g) for g in range(64)), f"{len(sent)} GPUs send")


def l5(out, hashes):
    import random
    rng = random.Random(1)
    span_ns = 10_000_000
    for n in (10_000, 100_000, 1_000_000):
        flows = []
        for _ in range(n):
            a, b = rng.sample(range(GPUS), 2)
            flows.append((a, b, 4096, rng.randrange(span_ns)))
        r = simlib.run(TOPO, flows, out / f"inject_{n}", cc="hpcc", timeout=3600)
        check(f"L5 {n} injected flows finished", simlib.finished(r, n),
              f"{r['wall']:.1f} s, {r['rss_kb'] // 1024} MB, {r['rss_kb'] * 1024 / n:.0f} B per flow")
    r = simlib.run(TOPO, [(0, 8, 4096, i * 100) for i in range(65537)], out / "pair_65537", cc="hpcc", timeout=600)
    check("L5 65537 flows between one pair are refused", r["rc"] != 0 and "more than 65536" in r["log"])
    # sport wrap onto injected flows: see tests/s3/dag.py d4 (FIX-020)


def l6(out, hashes):
    fp, ig, wg = 10000, 20000, 30000
    r = run_one(out, "compute_only", 8, [f"l{i} -1 {fp} NONE 0 {ig} NONE 0 {wg} NONE 0 100" for i in range(3)])
    end = int(r["meta"].get("end_ns", -1))
    check("L6 compute only: end = sum of compute times", ok_run(r) and abs(end - 3 * (fp + ig + wg)) <= 100,
          f"end {end} ns, sum {3 * (fp + ig + wg)} ns")
    size, busy = 64 * 1024 * 1024, 1000000
    # backward runs l1 then l0: l1's weight-gradient AllReduce should overlap l0's 1 ms input-gradient compute
    alone = run_one(out, "wg_alone", 8, ["l0 -1 1 NONE 0 1 NONE 0 1 NONE 0 100",
                                         f"l1 -1 1 NONE 0 1 NONE 0 1 ALLREDUCE {size} 100"])
    both = run_one(out, "wg_overlap", 8, [f"l0 -1 1 NONE 0 {busy} NONE 0 1 NONE 0 100",
                                          f"l1 -1 1 NONE 0 1 NONE 0 1 ALLREDUCE {size} 100"])
    hashes["wg_overlap"] = simlib.content_hash(both["dir"]) if both["rc"] == 0 else "failed"
    t_comm, t_both = int(alone["meta"].get("end_ns", -1)), int(both["meta"].get("end_ns", -1))
    check("L6 weight-gradient comm overlaps the next layer's compute: end ~ max(comm, compute), not the sum",
          ok_run(alone) and ok_run(both) and t_both < t_comm + busy // 10 and t_both >= max(t_comm, busy),
          f"comm alone {t_comm} ns, with 1 ms compute {t_both} ns, sum {t_comm + busy} ns")


def main():
    args = sys.argv[1:]
    save = compare = None
    if "--save" in args:
        save = Path(args.pop(args.index("--save") + 1)); args.remove("--save")
    if "--compare" in args:
        compare = Path(args.pop(args.index("--compare") + 1)); args.remove("--compare")
    out = Path(args[0]); out.mkdir(parents=True, exist_ok=False)
    tests = args[1:] or ["l1", "l2", "l3", "l4", "l6"]
    hashes = {}
    if "l1" in tests:
        l1(out, hashes)
        l1_empty(out, hashes)
    for t, fn in (("l2", l2), ("l3", l3), ("l4", l4), ("l5", l5), ("l6", l6)):
        if t in tests:
            fn(out, hashes)
    if save:
        save.write_text("".join(f"{k} {v}\n" for k, v in hashes.items()))
        print(f"saved {len(hashes)} hashes to {save}")
    if compare:
        ref = dict(l.split() for l in compare.read_text().splitlines() if l.strip())
        for k, v in hashes.items():
            if k in ref:
                check(f"same as reference: {k}", v == ref[k], f"{v} vs {ref[k]}")
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
