#!/usr/bin/env python3
"""S2.7 stability R1 and R2 (docs/s2-network.md section 5.3).

    python3 SimAI-exp/tests/s2/stress.py <out dir> [r1] [r2]      (default: both)

R1  every 512-GPU topology, DCQCN/TIMELY/HPCC x SEED 1-5: a full permutation where each server sends to another
    server (a random derangement of servers, a random GPU-to-GPU matching inside each pair), 16 MiB per GPU.
    Every run must finish with no drop inside the memory cap; makespan, PFC pauses, wall time and RSS are reported.
R2  T-RO51_512g SEED 1, each CC again with 1 thread: same content hash as the 8-thread run of R1.

The permutation is drawn from random.Random(SEED), so a SEED fixes both the traffic and the simulator's SEED.
Every simulation runs under a hard memory cap with swap disabled.
"""
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import simlib  # noqa: E402

TOPOS = ["T-RO51_512g", "T-HPN_512g", "T-RO25_512g", "T-ToR_512g"]
SEEDS = range(1, 6)
SIZE = 16 << 20
MEM_CAP_KB = 6 * 1024 * 1024
check = simlib.Checks()


def permutation(gpus, seed):
    rng = random.Random(seed)
    servers = gpus // simlib.GPS
    while True:
        dst = list(range(servers))
        rng.shuffle(dst)
        if all(s != d for s, d in enumerate(dst)):
            break
    flows = []
    for s, d in enumerate(dst):
        local = list(range(simlib.GPS))
        rng.shuffle(local)
        flows += [(s * simlib.GPS + i, d * simlib.GPS + local[i], SIZE, 0) for i in range(simlib.GPS)]
    return flows


def run(topo, cc, seed, out, threads=8):
    path = ROOT / "SimAI-exp/topo/s1" / topo
    flows = permutation(simlib.Topo(path).gpus, seed)
    r = simlib.run(path, flows, out, threads=threads, cc=cc, settings={"SEED": seed}, timeout=7200)
    return topo, cc, seed, len(flows), r


def r1(out):
    jobs = [(topo, cc, seed, out / f"{topo}_{cc}_s{seed}") for topo in TOPOS for cc in simlib.CCS for seed in SEEDS]
    with ThreadPoolExecutor(3) as ex:
        runs = list(ex.map(lambda j: run(*j), jobs))
    for topo in TOPOS:
        for cc in simlib.CCS:
            rows = [x for x in runs if x[0] == topo and x[1] == cc]
            bad = [f"s{seed}: rc={r['rc']} {r['meta'].get('status')} fct {len(r['fct'])}/{n} drop={r['dropped']}"
                   for _, _, seed, n, r in rows if not simlib.finished(r, n)]
            rss = max(r["rss_kb"] for *_, r in rows)
            spans = [max(f["start"] + f["fct"] for f in r["fct"]) / max(f["standalone"] for f in r["fct"])
                     for *_, r in rows if r["fct"]]
            pauses = [len([x for x in simlib.read_csv(r["dir"], "pfc") if x[4] == 1]) for *_, r in rows]
            walls = [r["wall"] for *_, r in rows]
            check(f"R1 {topo} {cc} x {len(rows)} SEEDs: all finished, no drop, RSS {rss / 1024:.0f} MB under the cap "
                  f"(makespan / single-flow time {min(spans, default=0):.2f}-{max(spans, default=0):.2f}, "
                  f"PFC pauses {min(pauses)}-{max(pauses)}, wall {min(walls):.0f}-{max(walls):.0f} s)",
                  not bad and rss < MEM_CAP_KB, "; ".join(bad))


def r2(out):
    topo = "T-RO51_512g"
    for cc in simlib.CCS:
        ref = out / f"{topo}_{cc}_s1"
        if not (ref / "fct.txt").exists():
            run(topo, cc, 1, ref)
        *_, n, r = run(topo, cc, 1, out / f"{topo}_{cc}_s1_t1", threads=1)
        a, b = simlib.content_hash(ref), simlib.content_hash(r["dir"])
        check(f"R2 {topo} {cc} SEED 1: 1 thread and 8 threads give the same content ({b} / {a}; "
              f"1 thread {r['wall']:.0f} s)", simlib.finished(r, n) and a == b)


def main():
    out = Path(sys.argv[1])
    which = sys.argv[2:] or ["r1", "r2"]
    if "r1" in which:
        r1(out)
    if "r2" in which:
        r2(out)
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
