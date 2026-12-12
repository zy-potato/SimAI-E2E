#!/usr/bin/env python3
"""S4.2 RC2 baselines on persistent connections (FIX-028, docs/s4-baselines.md section 6).

    python3 SimAI-exp/tests/s4/rc2.py <out dir> [q1] [q2] [q3] [q4]

The traffic is the K2 case of conn.py: one DP ReduceScatter (352 MiB, 16 ranks) on T-ToR_128g, DCQCN, SEED 1-3,
against T-RO51_128g (single path) for the time without collisions.

Q1  static multi-QP (QP scaling, QPS_PER_CONNECTION 4, QP_SPLIT 1): every cross-rack pair uses 4 sports carrying a
    quarter of each message; the window follows the realized collision (most bytes on one ToR uplink), which is
    lower on average than with one QP
Q2  QP_SPLIT 0: whole messages take the 4 QPs of a connection in turn
Q3  ideal sport assignment: a run's CONN_OUTPUT_FILE lists every QP with its bytes; with it as SPORT_PLAN_FILE no
    ToR uplink carries more than one connection and T-ToR / T-RO51 is close to 1
Q4  thread count: Q1 and Q3 runs with 1 and 8 threads give the same content

Every simulation runs under a hard memory cap with swap disabled (tests/simlib.py).
"""
import collections
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import simlib  # noqa: E402
from conn import RS_SIZE, TOPO, span, uplink_load, workload  # noqa: E402

check = simlib.Checks()
SEEDS = (1, 2, 3)
CONN_BYTES = RS_SIZE // 16 * 15


def rs(out, topo, seed, settings=None, threads=8):
    d = Path(out)
    d.mkdir(parents=True)
    workload(d / "workload.txt", [f"op -1 1 NONE 0 1 NONE 0 1 REDUCESCATTER {RS_SIZE} 100"])
    return simlib.run(TOPO / topo, [], d / "run", cc="dcqcn", workload=d / "workload.txt", threads=threads,
                      settings={"SEED": seed, **(settings or {})}, timeout=1800)


def run_many(jobs):
    """jobs: name -> (out, topo, seed, settings); two at a time."""
    with ThreadPoolExecutor(2) as ex:
        return dict(zip(jobs, ex.map(lambda j: rs(*jobs[j]), jobs)))


def cross(r):
    return [f for f in r["fct"] if f["src"] // 16 != f["dst"] // 16]  # T-ToR_128g: 16 GPUs per ToR


def sports(r):
    s = collections.defaultdict(set)
    for f in cross(r):
        s[(f["src"], f["dst"])].add(f["sport"])
    return s


def q1(out, base):
    res = run_many({s: (out / "q1" / f"s{s}", "T-ToR_128g", s, {"QPS_PER_CONNECTION": 4}) for s in SEEDS})
    loads = {}
    for s, r in res.items():
        if not check(f"Q1 SEED {s}: finished", simlib.finished(r, 1920 * 4)):
            continue
        sp = sports(r)
        sizes = {f["size"] for f in cross(r)}
        check(f"Q1 SEED {s}: 4 sports per cross-rack pair, a quarter of each message on each",
              {len(v) for v in sp.values()} == {4} and sizes == {RS_SIZE // 16 // 4}, f"sizes {sorted(sizes)[:3]}")
        ratio, loads[s] = span(r) / span(base["ro51"]), uplink_load(r, "T-ToR_128g")
        # upper bound: DCQCN uses 0.66-0.80 of a shared bottleneck egress (S2 C3), so the span can reach load / 0.66;
        # 1.25 x load held before FIX-031, when a rate-cut QP also lost the time it waited behind its NIC's other QPs
        check(f"Q1 SEED {s}: T-ToR / T-RO51 close to the realized collision", 0.8 * loads[s] <= ratio <= loads[s] / 0.66,
              f"{span(r):.0f} us, ratio {ratio:.2f}, busiest uplink {loads[s]:.2f} connections")
    if loads:
        one = sum(base["load1"].values()) / len(base["load1"])
        four = sum(loads.values()) / len(loads)
        check("Q1 the busiest uplink carries less with 4 QPs per connection (mean of the SEEDs)", four < one,
              f"4 QPs {four:.2f}, 1 QP {one:.2f}")


def q2(out):
    r = rs(out / "q2", "T-ToR_128g", 1, {"QPS_PER_CONNECTION": 4, "QP_SPLIT": 0})
    if not check("Q2 finished", simlib.finished(r, 1920)):
        return
    by = collections.defaultdict(list)
    for f in r["fct"]:
        by[(f["src"], f["dst"])].append((f["start"], f["sport"]))
    ok = True
    for v in by.values():
        seq = [p for _, p in sorted(v)]
        ok &= len(set(seq)) == 4 and all(seq[i] == seq[i % 4] for i in range(len(seq)))
    check("Q2 the messages of each connection take its 4 QPs in turn", ok, f"{len(by)} pairs")


def q3(out, base):
    plan = out / "q3" / "plan.txt"
    first = base["tor1"][1]
    text = (first["dir"] / "conn.txt").read_text()
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(text)
    per = collections.Counter()
    for f in first["fct"]:
        per[(f["src"], f["dst"], f["sport"])] += f["size"]
    rows = [l.split() for l in text.splitlines()]
    check("Q3 CONN_OUTPUT_FILE lists every QP with the bytes it carried", len(rows) == len(per) and all(
        per[(int(x[0]), int(x[1]), int(x[6]))] == int(x[7]) for x in rows), f"{len(rows)} QPs")
    res = run_many({s: (out / "q3" / f"s{s}", "T-ToR_128g", s, {"SPORT_PLAN_FILE": plan}) for s in SEEDS})
    for s, r in res.items():
        if not check(f"Q3 SEED {s}: finished", simlib.finished(r, 1920)):
            continue
        ratio, load = span(r) / span(base["ro51"]), uplink_load(r, "T-ToR_128g")
        check(f"Q3 SEED {s}: one connection per uplink at most, T-ToR / T-RO51 close to 1", load < 1.1 and ratio < 1.15,
              f"{span(r):.0f} us, ratio {ratio:.2f}, busiest uplink {load:.2f} connections (1 QP: {base['load1'][s]:.2f})")


def q4(out, plan):
    for name, settings in (("qp4", {"QPS_PER_CONNECTION": 4}), ("plan", {"SPORT_PLAN_FILE": plan})):
        h = {}
        for th in (1, 8):
            r = rs(out / "q4" / f"{name}_t{th}", "T-ToR_128g", 2, settings, threads=th)
            h[th] = simlib.content_hash(r["dir"]) if r["rc"] == 0 and r["meta"].get("status") == "finished" else "failed"
        check(f"Q4 {name}: 1 and 8 threads give the same content", h[1] == h[8] != "failed", str(h))


def main():
    out = Path(sys.argv[1])
    parts = sys.argv[2:] or ["q1", "q2", "q3", "q4"]
    out.mkdir(parents=True, exist_ok=False)
    jobs = {("tor1", s): (out / "base" / f"tor_s{s}", "T-ToR_128g", s, {"CONN_OUTPUT_FILE": "conn.txt"}) for s in SEEDS}
    jobs["ro51"] = (out / "base" / "ro51", "T-RO51_128g", 1, None)
    res = run_many(jobs)
    base = {"ro51": res["ro51"], "tor1": {s: res[("tor1", s)] for s in SEEDS}}
    base["load1"] = {s: uplink_load(base["tor1"][s], "T-ToR_128g") for s in SEEDS}
    check("base runs finished", all(simlib.finished(r, 1920) for r in res.values()))
    for p in parts:
        if p == "q1":
            q1(out, base)
        elif p == "q2":
            q2(out)
        elif p == "q3":
            q3(out, base)
        elif p == "q4":
            q4(out, out / "q3" / "plan.txt")
    return check.summary()


if __name__ == "__main__":
    sys.exit(main())
