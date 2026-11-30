#!/usr/bin/env python3
"""S3.6 inference workload checks I1-I4 (docs/s3-workload.md section 5.4).

    python3 SimAI-exp/tests/s3/infer.py <out dir> [i1] [i2] [i3] [i4]

I1 (no simulation): request lengths drawn by the generator match the Azure trace (two-sample KS statistic below
   the 1% critical value); inter-arrival times are exponential with the configured rate (KS against Exp).
I2 (no simulation): each KV flow = input x 70,272 bytes; per (step, layer, micro-batch) every combine flow h <- g
   returns exactly the copies of the dispatch flow g -> h (bytes / 14,336 = bytes / 7,392); each GPU's micro-batch
   sends batch x 8 copies in total (minus those for its own experts).
I3 (ns-3, T-RO51_128g): with KV flows only at low load and DCQCN (which reaches line rate), every KV transfer that
   overlaps no other one runs at its standalone time (slowdown <= 1.01); HPCC is run too and only recorded (it
   holds about 0.90 of line rate on multi-hop paths, docs/s3-workload.md 7.6). With decode only (HPCC), TPOT is
   the calibrated compute time (47.6 ms) within 5% (the dual micro-batch pipeline hides the All-to-All).
I4 (ns-3): KV + decode at load 0.2, 0.5, 0.9: runs finish; KV slowdown, TTFT and TPOT recorded (mean TPOT does not
   fall as the load, and with it the decode batch, grows).
"""
import collections
import csv
import json
import math
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(ROOT / "SimAI-exp/workloads/generators"))
sys.path.insert(0, str(ROOT / "SimAI-runs/analysis"))
import infer_flows as IF  # noqa: E402
import infer_metrics  # noqa: E402
import simlib  # noqa: E402

GEN = ROOT / "SimAI-exp/workloads/generators/infer_flows.py"
TOPO = ROOT / "SimAI-exp/topo/s1/T-RO51_128g"
check = simlib.Checks()


def ks2(a, b):
    a, b = sorted(a), sorted(b)
    i = j = 0
    d = 0.0
    while i < len(a) and j < len(b):
        x = min(a[i], b[j])
        while i < len(a) and a[i] == x:
            i += 1
        while j < len(b) and b[j] == x:
            j += 1
        d = max(d, abs(i / len(a) - j / len(b)))
    return d


def i1(out):
    class A:
        warmup, window = 30.0, 60.0
    lengths = IF.read_trace("conv")
    rng = random.Random(3)
    rate = 200.0
    reqs = IF.requests(A, rng, lengths, rate)
    n = len(reqs)
    for idx, name in ((0, "input"), (1, "output")):
        d = ks2([r[name] for r in reqs], [l[idx] for l in lengths])
        crit = 1.63 * math.sqrt((n + len(lengths)) / (n * len(lengths)))
        check(f"I1 {name} lengths match the trace (KS {d:.4f} < 1% critical {crit:.4f}, {n} requests)", d < crit)
    # arrivals of requests that start and finish inside [5 s, 50 s] are all present (prefill queues stay short)
    t = sorted(r["arrival_ns"] for r in reqs if 5e9 <= r["arrival_ns"] <= 50e9)
    gaps = sorted((b - a) / 1e9 for a, b in zip(t, t[1:]))
    d = max(max(abs((k + 1) / len(gaps) - (1 - math.exp(-rate * g))), abs(k / len(gaps) - (1 - math.exp(-rate * g))))
            for k, g in enumerate(gaps))
    crit = 1.63 / math.sqrt(len(gaps))
    check(f"I1 inter-arrival times exponential at {rate}/s (KS {d:.4f} < {crit:.4f}, {len(gaps)} gaps)", d < crit)


def generate(out, name, *args):
    d = out / name
    subprocess.run([sys.executable, str(GEN), "--out", str(d), *args], check=True, stdout=subprocess.DEVNULL)
    return d, json.loads((d / "manifest.json").read_text())


def i2(out):
    d, man = generate(out, "gen_i2", "--load", "0.8", "--steps", "1")
    rows = list(csv.DictReader(open(d / "flows.csv")))
    reqs = {r["request"]: r for r in csv.DictReader(open(d / "requests.csv"))}
    kv = [r for r in rows if r["kind"] == "kv"]
    check("I2 KV flow = input x 70,272 bytes", kv and all(int(r["size"]) == int(reqs[r["request"]]["input"]) * 70272 for r in kv),
          f"{len(kv)} KV flows")
    disp, comb = {}, {}
    sent = collections.Counter()
    for r in rows:
        key = (r["step"], r["layer"], r["mb"])
        if r["kind"] == "dispatch":
            disp[key + (r["src"], r["dst"])] = int(r["size"])
            sent[key + (r["src"],)] += int(r["size"]) // 7392
        elif r["kind"] == "combine":
            comb[key + (r["dst"], r["src"])] = int(r["size"])
    mirror = all(disp.get(k, 0) // 7392 == v // 14336 and v % 14336 == 0 for k, v in comb.items()) and len(comb) == len(disp)
    check("I2 every combine returns the copies of its dispatch (bytes / 14,336 = bytes / 7,392)", mirror,
          f"{len(disp)} dispatch, {len(comb)} combine flows")
    batch_mb = man["batch_per_gpu"] // 2
    ok = all(v <= batch_mb * 8 for v in sent.values()) and sum(sent.values()) / len(sent) > batch_mb * 8 * 0.95 * 60 / 64
    check(f"I2 each micro-batch sends at most batch x 8 = {batch_mb * 8} copies, about 63/64 of them off-GPU", ok,
          f"mean {sum(sent.values()) / len(sent):.1f}")


def run_in(out, name, *args, timeout=3600, cc="hpcc"):
    d, man = generate(out, f"gen_{name}", *args)
    r = simlib.run(TOPO, (d / "flow.txt").read_text(), out / name, cc=cc, timeout=timeout,
                   settings={"MON_END": 10_000_000})
    lines = man["lines"]
    nflows = lines.get("kv", 0) + lines.get("dispatch", 0) + lines.get("combine", 0)
    ok = simlib.finished(r, nflows)
    m = infer_metrics.metrics(d, r["dir"]) if ok else None
    return r, man, m, ok, nflows


def fmt(m):
    s = lambda k, scale=1e6: f"{k} mean {m[k]['mean'] / scale:.3f} p50 {m[k]['p50'] / scale:.3f} p99 {m[k]['p99'] / scale:.3f}"
    return "; ".join([s("tpot_ns"), s("kv_fct_ns"), f"kv slowdown mean {m['kv_slowdown']['mean']:.3f} p99 {m['kv_slowdown']['p99']:.3f}",
                      s("ttft_ns", 1e9).replace("ttft_ns", "ttft_s")])


def isolated_slowdowns(r):
    """Slowdowns of the flows of a run that overlap no other flow in time."""
    fl = [(f["start"], f["start"] + f["fct"], f["fct"] / f["standalone"]) for f in r["fct"]]
    fl.sort()
    res = []
    for i, (s, e, v) in enumerate(fl):
        prev_end = max((x[1] for x in fl[:i]), default=-1)
        next_start = fl[i + 1][0] if i + 1 < len(fl) else float("inf")
        if prev_end <= s and e <= next_start:
            res.append(v)
    return res


def i3(out):
    for cc in ("dcqcn", "hpcc"):
        r, man, m, ok, n = run_in(out, f"i3_kv_{cc}", "--load", "0.2", "--steps", "3", "--no-decode", "--window", "2", cc=cc)
        check(f"I3 KV only (load 0.2, 2 s, {cc}): finished", ok, f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, {n} flows")
        if not ok:
            continue
        iso = isolated_slowdowns(r)
        detail = (f"{len(iso)} of {m['kv_slowdown']['n']} transfers overlap no other; their slowdown "
                  f"{min(iso):.4f}-{max(iso):.4f}; all transfers mean {m['kv_slowdown']['mean']:.4f} max {m['kv_slowdown']['max']:.4f}")
        if cc == "dcqcn":
            check("I3 KV only, DCQCN: a transfer that overlaps no other runs at its standalone time (<= 1.01)",
                  iso and max(iso) <= 1.01, detail)
        else:
            check("I3 KV only, HPCC: recorded (multi-hop utilisation about 0.90)", True, detail)
    r, man, m, ok, n = run_in(out, "i3_decode", "--load", "0.8", "--steps", "3", "--no-kv")
    check("I3 decode only (load 0.8, 3 steps): finished", ok, f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, {n} flows")
    if ok:
        want = man["tpot_compute_ns"]
        check(f"I3 decode only: TPOT = compute {want / 1e6:.2f} ms within 5%", abs(m["tpot_ns"]["max"] / want - 1) <= 0.05
              and abs(m["tpot_ns"]["p50"] / want - 1) <= 0.05, fmt(m))


def i4(out):
    tpots = []
    for load in ("0.2", "0.5", "0.9"):
        r, man, m, ok, n = run_in(out, f"i4_{load}", "--load", load, "--steps", "3")
        check(f"I4 load {load} (batch {man['batch_per_gpu']}/GPU, {man['requests_in_window']} KV transfers): finished", ok,
              f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, {n} flows" + (f"; {fmt(m)}" if ok else ""))
        if ok:
            tpots.append(m["tpot_ns"]["mean"])
    check("I4 mean TPOT does not fall as the load grows", len(tpots) == 3 and tpots == sorted(tpots),
          ", ".join(f"{t / 1e6:.3f} ms" for t in tpots))


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=False)
    tests = sys.argv[2:] or ["i1", "i2", "i3", "i4"]
    for t, fn in (("i1", i1), ("i2", i2), ("i3", i3), ("i4", i4)):
        if t in tests:
            fn(out)
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
