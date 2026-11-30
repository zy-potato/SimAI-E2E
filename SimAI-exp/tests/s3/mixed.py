#!/usr/bin/env python3
"""S3.7 training + inference checks M1-M3 (docs/s3-workload.md section 5.5). T-RO51_128g, HPCC.

    python3 SimAI-exp/tests/s3/mixed.py <out dir> [m1] [m2] [m3]

M1: a training job on part of the topology (FIX-021): TR-D with all_gpus 64 runs on GPUs 0-63 only; every one of
    them sends exactly the manifest's network bytes, no other GPU sends anything.
M2: MX-sep: TR-D on servers 0-7 (64 GPUs) and inference on servers 8-15 (prefill 32 GPUs, decode 32 GPUs). Both
    finish; training bytes as in M1; inference metrics and the training window recorded against each alone.
M3: MX-shared: TR-D on all 128 GPUs and inference traffic from the same GPUs (prefill 0-63, decode 64-127). Both
    finish; training bytes as alone; window times recorded.
"""
import collections
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(ROOT / "SimAI-runs/analysis"))
import infer_metrics  # noqa: E402
import simlib  # noqa: E402

GEN = ROOT / "SimAI-exp/workloads/generators"
TOPO = ROOT / "SimAI-exp/topo/s1/T-RO51_128g"
check = simlib.Checks()


def gen(out, script, name, *args):
    d = out / name
    subprocess.run([sys.executable, str(GEN / script), *args, "--out", str(d)], check=True, stdout=subprocess.DEVNULL)
    return d, json.loads((d / "manifest.json").read_text())


def run(out, name, workload, flows=None):
    r = simlib.run(TOPO, flows if flows is not None else [], out / name, cc="hpcc", workload=workload, timeout=7200,
                   settings={"MON_END": 10_000_000})
    return r


def training_bytes(r, man, gpus):
    """Network bytes per GPU of the flows between the given GPUs (M1 has no injected flows)."""
    net = collections.Counter()
    for f in r["fct"]:
        if f["src"] // 8 != f["dst"] // 8 and f["src"] in gpus and f["dst"] in gpus:
            net[f["src"]] += f["size"]
    return net


def injected_keys(d):
    keys = set()
    with open(d / "flows.csv") as f:
        next(f)
        for line in f:
            i, src, dst, size, sport = line.split(",")[:5]
            if int(size):
                keys.add((int(src), int(dst), int(sport)))
    return keys


def collective_net_bytes(r, inj):
    net = collections.Counter()
    for f in r["fct"]:
        if (f["src"], f["dst"], f["sport"]) not in inj and f["src"] // 8 != f["dst"] // 8:
            net[f["src"]] += f["size"]
    return net


def m1(out):
    d, man = gen(out, "train_workload.py", "tr-d_64g", "tr-d", "--gpus", "64")
    r = run(out, "m1", d / "workload.txt")
    net = training_bytes(r, man, set(range(128)))
    others = [f for f in r["fct"] if f["src"] >= 64 or f["dst"] >= 64]
    check("M1 TR-D on 64 of 128 GPUs finished", r["rc"] == 0 and r["meta"].get("status") == "finished",
          f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, end {int(r['meta'].get('end_ns', 0)) / 1e6:.2f} ms")
    check("M1 only GPUs 0-63 carry traffic; each sends the manifest's network bytes",
          not others and set(net) == set(range(64)) and set(net.values()) == {man["totals"]["net_bytes_per_gpu"]},
          f"{len(others)} flows touch GPUs 64-127; values {sorted(set(net.values()))[:3]}")
    return r, man


def m2(out, alone_train):
    d, man = gen(out, "train_workload.py", "tr-d_64g_m2", "tr-d", "--gpus", "64")
    di, mi = gen(out, "infer_flows.py", "in_sep", "--load", "0.8", "--steps", "3", "--prefill", "64-95", "--decode", "96-127")
    ri = simlib.run(TOPO, (di / "flow.txt").read_text(), out / "m2_infer_alone", cc="hpcc", timeout=7200,
                    settings={"MON_END": 10_000_000})
    alone = infer_metrics.metrics(di, ri["dir"])
    r = run(out, "m2", d / "workload.txt", (di / "flow.txt").read_text())
    inj = injected_keys(di)
    net = collective_net_bytes(r, inj)
    lines = mi["lines"]
    n_inj = lines.get("kv", 0) + lines.get("dispatch", 0) + lines.get("combine", 0)
    check("M2 MX-sep (TR-D on servers 0-7, inference on 8-15) finished, all injected flows done",
          r["rc"] == 0 and r["meta"].get("status") == "finished" and sum(1 for f in r["fct"] if (f["src"], f["dst"], f["sport"]) in inj) == n_inj,
          f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, {len(r['fct'])} flows")
    check("M2 training GPUs send the manifest's network bytes", set(net) == set(range(64)) and
          set(net.values()) == {man["totals"]["net_bytes_per_gpu"]}, f"{sorted(set(net.values()))[:3]}")
    mixed = infer_metrics.metrics(di, r["dir"])
    tr_alone = max(f["start"] + f["fct"] for f in alone_train["fct"])
    tr_mixed = max(f["start"] + f["fct"] for f in r["fct"] if (f["src"], f["dst"], f["sport"]) not in inj)
    check("M2 recorded: training window and inference metrics, alone vs together", True,
          f"training {tr_alone / 1e6:.2f} -> {tr_mixed / 1e6:.2f} ms; TPOT p99 {alone['tpot_ns']['p99'] / 1e6:.3f} -> "
          f"{mixed['tpot_ns']['p99'] / 1e6:.3f} ms; KV slowdown mean {alone['kv_slowdown']['mean']:.3f} -> {mixed['kv_slowdown']['mean']:.3f}")


def m3(out):
    d, man = gen(out, "train_workload.py", "tr-d_128g", "tr-d", "--gpus", "128")
    di, mi = gen(out, "infer_flows.py", "in_shared", "--load", "0.8", "--steps", "3")
    r = run(out, "m3", d / "workload.txt", (di / "flow.txt").read_text())
    inj = injected_keys(di)
    net = collective_net_bytes(r, inj)
    lines = mi["lines"]
    n_inj = lines.get("kv", 0) + lines.get("dispatch", 0) + lines.get("combine", 0)
    check("M3 MX-shared (TR-D on all 128 GPUs, inference traffic from the same NICs) finished, all injected flows done",
          r["rc"] == 0 and r["meta"].get("status") == "finished" and sum(1 for f in r["fct"] if (f["src"], f["dst"], f["sport"]) in inj) == n_inj,
          f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, {len(r['fct'])} flows")
    check("M3 training GPUs send the manifest's network bytes", set(net.values()) == {man["totals"]["net_bytes_per_gpu"]}
          and len(net) == 128, f"{sorted(set(net.values()))[:3]}")
    m = infer_metrics.metrics(di, r["dir"])
    tr = max(f["start"] + f["fct"] for f in r["fct"] if (f["src"], f["dst"], f["sport"]) not in inj)
    check("M3 recorded: training window and inference metrics together", True,
          f"training {tr / 1e6:.2f} ms (alone 86.73 ms, train.py); TPOT p50/p99 {m['tpot_ns']['p50'] / 1e6:.3f}/"
          f"{m['tpot_ns']['p99'] / 1e6:.3f} ms; KV slowdown mean {m['kv_slowdown']['mean']:.3f} p99 {m['kv_slowdown']['p99']:.3f}")


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=False)
    tests = sys.argv[2:] or ["m1", "m2", "m3"]
    alone = None
    if "m1" in tests or "m2" in tests:
        alone, _ = m1(out)
    if "m2" in tests:
        m2(out, alone)
    if "m3" in tests:
        m3(out)
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
