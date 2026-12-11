#!/usr/bin/env python3
"""S4.4 priority groups (G5, FIX-029, docs/s4-baselines.md section 7).

    python3 SimAI-exp/tests/s4/prio.py <out dir> [p1] [p2] [p3]

P1  NIC: GPU 0 sends a 64 MiB flow (pg 3) to GPU 8 and, 100 us later, a 16 MiB flow (pg 1) to GPU 16 (different
    destinations, no shared switch port). PRIORITY_SCHED 0: the two share the NIC; 1: the pg 1 flow runs at its
    standalone time and the pg 3 flow waits for it
P2  switch: GPU 8 (pg 3, 64 MiB) and, 100 us later, GPU 16 (pg 1, 16 MiB) send to GPU 0 through one ASW egress port.
    PRIORITY_SCHED 1: the pg 1 flow is close to its standalone time; 0: both share the port
P3  COLL_PG: the packets of a collective go into that queue (switch queue lengths are recorded per queue)

T-RO51_128g (one ASW per rail: GPUs 0, 8, 16 are on rail 0), SEED 1; DCQCN checked, TIMELY and HPCC recorded. Every simulation runs under a
hard memory cap with swap disabled (tests/simlib.py).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import simlib  # noqa: E402
from conn import RS_SIZE, TOPO, workload  # noqa: E402

check = simlib.Checks()
MIB = 2**20
T = TOPO / "T-RO51_128g"


def slowdowns(r):
    """sport-independent: by size (the two flows differ in size)."""
    return {f["size"]: f["fct"] / f["standalone"] for f in r["fct"]}


def pair(out, flows, label):
    """DCQCN shows the mechanism (its rate stays at line rate without congestion). HPCC and TIMELY are recorded: the
    NIC paces a QP from the actual start of its last packet, so a QP paced just below line rate loses the time a
    lower-priority packet takes when it slips into the gap (P1); HPCC's INT carries the port's total queue, so a
    starved low-priority queue makes HPCC cut the high-priority flow (P2). See docs/s4-baselines.md section 7."""
    for cc in ("dcqcn", "timely", "hpcc"):
        res = {}
        for sched in (0, 1):
            r = simlib.run(T, flows, out / f"{cc}_s{sched}", cc=cc, settings={"SEED": 1, "PRIORITY_SCHED": sched})
            res[sched] = slowdowns(r) if simlib.finished(r, 2) else None
        if not check(f"{label} {cc}: finished", res[0] and res[1]):
            continue
        hi0, hi1 = res[0][16 * MIB], res[1][16 * MIB]
        lo0, lo1 = res[0][64 * MIB], res[1][64 * MIB]
        text = f"pg 1 slowdown RR {hi0:.2f} -> strict {hi1:.2f}; pg 3 {lo0:.2f} -> {lo1:.2f}"
        if cc == "dcqcn":
            check(f"{label} {cc}: strict priority runs the pg 1 flow near its standalone time and ahead of round robin",
                  hi1 <= 1.1 and hi1 < hi0 - 0.3 and lo1 >= lo0 - 0.05, text)
        else:
            check(f"{label} {cc}: recorded", True, text)


def p1(out):
    pair(out / "p1", [(0, 8, 64 * MIB, 0, 3), (0, 16, 16 * MIB, 100000, 1)], "P1 NIC")


def p2(out):
    pair(out / "p2", [(8, 0, 64 * MIB, 0, 3), (16, 0, 16 * MIB, 100000, 1)], "P2 switch")


def p3(out):
    d = out / "p3"
    d.mkdir(parents=True)
    workload(d / "workload.txt", [f"op -1 1 NONE 0 1 NONE 0 1 REDUCESCATTER {RS_SIZE} 100"])
    r = simlib.run(TOPO / "T-ToR_128g", [], d / "run", cc="dcqcn", workload=d / "workload.txt",
                   settings={"SEED": 1, "COLL_PG": 2, "QLEN_MON_INTERVAL": 10})
    queues = {row[3] for row in simlib.read_csv(r["dir"], "qlen") if row[4] > 0}
    check("P3 COLL_PG 2: finished, data queued only in queue 2", simlib.finished(r, 1920) and queues <= {0, 2} and 2 in queues,
          f"queues with data {sorted(queues)}")


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    for p in sys.argv[2:] or ["p1", "p2", "p3"]:
        {"p1": p1, "p2": p2, "p3": p3}[p](out)
    return check.summary()


if __name__ == "__main__":
    sys.exit(main())
