#!/usr/bin/env python3
"""S4.5 RC3 framework-layer baselines (FIX-030, docs/s4-baselines.md section 9).

    python3 SimAI-exp/tests/s4/fw.py <out dir> [f1] [f2] [f3] [f4]

F1  ByteScheduler-style (FW_SCHED 1, chunk 512 KiB, credit 2 MiB): GPU 0 sends 128 MiB of class pg 3 to GPU 8, and
    100 us later 32 MiB of class pg 1 to GPU 16. The gate releases the pg 1 chunks first once credit frees. The low
    class can still send what it had released when the pg 1 flow came and, once the pg 1 flow has no chunk left to
    release, what credit frees during its last chunks (both share the NIC), so the pg 1 slowdown is at most
    (32 + 2 x 2) / 32 plus a margin, against about 2 when both share the NIC; the network sees one priority (queue 3
    only) and every flow gets one fct.txt line
F2  collectives through the gate: a DP ReduceScatter on T-RO51_128g finishes with the same bytes and about the same
    window as without the gate; an EP All-to-All (TP 1, EP 8, many messages per GPU) finishes with the same flows
F3  Sincronia-style (FW_SCHED 2, PRIORITY_SCHED 1): coflows X = {0->8 10 MiB}, Y = {0->16 6 MiB, 24->8 6 MiB},
    Z = {32->8 3 MiB} ready together. BSSI orders Z, Y, X (smallest total bytes first would give Z, X, Y): pg 1, 2, 3
    in the coordinator's log; Z (rank 0) runs at its standalone time. Y and X are recorded: while Z has priority at
    GPU 8's port, Y's flow 24->8 queues behind it, gets ECN marks and DCQCN cuts it; X starts later at line rate
    and takes the bandwidth Y does not use (the switch serves the highest non-empty queue), so X can end first
F4  a random DAG of 600 flows (with coflows) finishes in both modes with 1 and 8 threads and the same content

T-RO51_128g, DCQCN, SEED 1. Every simulation runs under a hard memory cap with swap disabled (tests/simlib.py).
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import simlib  # noqa: E402
from conn import RS_SIZE, TOPO, span, workload  # noqa: E402

check = simlib.Checks()
MIB = 2**20
T = TOPO / "T-RO51_128g"
BS = {"FW_SCHED": 1, "FW_CHUNK_BYTES": MIB // 2, "FW_CREDIT_BYTES": 2 * MIB}


def f1(out):
    flows = [(0, 8, 128 * MIB, 0, 3), (0, 16, 32 * MIB, 100000, 1)]
    res = {}
    for name, st in (("off", {}), ("gate", BS)):
        r = simlib.run(T, flows, out / "f1" / name, settings={"SEED": 1, "QLEN_MON_INTERVAL": 1, **st})
        res[name] = r
        check(f"F1 {name}: finished, one fct line per flow", simlib.finished(r, 2))
    if all(simlib.finished(r, 2) for r in res.values()):
        sd = {k: {f["size"]: f["fct"] / f["standalone"] for f in r["fct"]} for k, r in res.items()}
        hi_off, hi_gate = sd["off"][32 * MIB], sd["gate"][32 * MIB]
        queues = {row[3] for row in simlib.read_csv(res["gate"]["dir"], "qlen") if row[4] > 0}
        check("F1 the gate releases the pg 1 flow ahead, waiting at most for the credit in flight",
              hi_gate <= (32 + 2 * 2) / 32 + 0.05 and hi_gate < hi_off - 0.3, f"pg 1 slowdown {hi_off:.2f} -> {hi_gate:.2f}")
        check("F1 the network sees one priority (data in queue 3 only)", queues <= {0, 3}, f"queues {sorted(queues)}")


def f2(out):
    res = {}
    for name, st in (("off", {}), ("gate", BS)):
        d = out / "f2" / name
        d.mkdir(parents=True)
        workload(d / "workload.txt", [f"op -1 1 NONE 0 1 NONE 0 1 REDUCESCATTER {RS_SIZE} 100"])
        res[name] = simlib.run(T, [], d / "run", workload=d / "workload.txt", settings={"SEED": 1, **st})
    ok = all(simlib.finished(r, 1920) for r in res.values())
    check("F2 a ReduceScatter through the gate finishes with the same bytes and about the same window",
          ok and sum(f["size"] for f in res["off"]["fct"]) == sum(f["size"] for f in res["gate"]["fct"])
          and abs(span(res["gate"]) / span(res["off"]) - 1) < 0.05,
          f"{span(res['off']):.0f} -> {span(res['gate']):.0f} us" if ok else "")


def f2b(out):
    """an EP All-to-All (TP 1, EP 8: many messages per GPU queue at the gate)"""
    res = {}
    for name, st in (("off", {}), ("gate", BS)):
        d = out / "f2b" / name
        d.mkdir(parents=True)
        workload(d / "workload.txt", ["op -1 1 ALLTOALL_EP 16777216 1 NONE 0 1 NONE 0 100"], tp=1, ep=8)
        res[name] = simlib.run(T, [], d / "run", workload=d / "workload.txt", settings={"SEED": 1, **st})
    ok = all(r["rc"] == 0 and r["meta"].get("status") == "finished" for r in res.values())
    check("F2 an All-to-All through the gate finishes with the same flows and bytes",
          ok and sorted((f["src"], f["dst"], f["size"]) for f in res["off"]["fct"]) ==
          sorted((f["src"], f["dst"], f["size"]) for f in res["gate"]["fct"]),
          f"{len(res['gate']['fct'])} flows, {span(res['off']):.0f} -> {span(res['gate']):.0f} us" if ok else "")


def f3(out):
    d = out / "f3"
    d.mkdir(parents=True)
    flows = [(0, 8, 10 * MIB, 0, 3), (0, 16, 6 * MIB, 0, 3), (24, 8, 6 * MIB, 0, 3), (32, 8, 3 * MIB, 0, 3)]
    (d / "coflows.txt").write_text("0 0\n1 1\n2 1\n3 2\n")  # X = 0, Y = 1, Z = 2
    r = simlib.run(T, flows, d / "run", settings={"SEED": 1, "FW_SCHED": 2, "PRIORITY_SCHED": 1,
                                                    "COFLOW_FILE": d / "coflows.txt", "SINC_LOG_FILE": "sinc.txt"})
    if not check("F3 finished", simlib.finished(r, 4)):
        return
    pg = {int(l.split()[1]): int(l.split()[4]) for l in (r["dir"] / "sinc.txt").read_text().splitlines()}
    check("F3 BSSI orders Z, Y, X: pg 1, 2, 3", pg == {3: 1, 1: 2, 2: 2, 0: 3}, str(pg))
    sd = {(f["src"], f["dst"]): f["fct"] / f["standalone"] for f in r["fct"]}
    check("F3 Z (rank 0, pg 1) runs at its standalone time; Y and X recorded", sd[(32, 8)] <= 1.05,
          f"slowdown Z {sd[(32, 8)]:.2f}, Y {sd[(0, 16)]:.2f} / {sd[(24, 8)]:.2f}, X {sd[(0, 8)]:.2f}")


def dag(n=600, seed=7):
    rnd = random.Random(seed)
    lines, cof = [f"DAG {n}"], []
    for i in range(n):
        src, dst = rnd.sample(range(0, 128, 4), 2)
        deps = rnd.sample(range(i), min(i, rnd.randint(0, 2))) if i > 20 else []
        lines.append(f"{i} {src} {dst} {rnd.choice([1, 3])} 100 {rnd.randint(1, 64) * 65536} "
                     f"{rnd.random() * 2e-4:.9f} {len(deps)} " + "".join(f"{x} " for x in deps) + f"{rnd.randint(0, 2000)}")
        cof.append(f"{i} {i // 6}")
    return "\n".join(lines) + "\n", "\n".join(cof) + "\n"


def f4(out):
    text, cof = dag()
    (out / "f4").mkdir(parents=True)
    (out / "f4" / "coflows.txt").write_text(cof)
    for name, st in (("bytescheduler", BS), ("sincronia", {"FW_SCHED": 2, "PRIORITY_SCHED": 1,
                                                          "COFLOW_FILE": out / "f4" / "coflows.txt"})):
        h = {}
        for th in (1, 8):
            r = simlib.run(T, text, out / "f4" / f"{name}_t{th}", threads=th, settings={"SEED": 1, **st})
            h[th] = simlib.content_hash(r["dir"]) if simlib.finished(r, 600) else "failed"
        check(f"F4 {name}: 600 DAG flows finish, 1 and 8 threads give the same content", h[1] == h[8] != "failed", str(h))


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    for p in sys.argv[2:] or ["f1", "f2", "f3", "f4"]:
        {"f1": f1, "f2": lambda o: (f2(o), f2b(o)), "f3": f3, "f4": f4}[p](out)
    return check.summary()


if __name__ == "__main__":
    sys.exit(main())
