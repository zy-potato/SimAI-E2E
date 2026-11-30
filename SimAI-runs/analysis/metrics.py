#!/usr/bin/env python3
"""Summary metrics of one run (docs/s3-workload.md S3.8).

    python3 SimAI-runs/analysis/metrics.py <run dir> [--flows <generator dir with flows.csv>] [--json out.json]

<run dir> is the directory with fct.txt and monitor/ (the runner's raw/, or a test's run directory).

- window: status and end time (monitor/meta.csv).
- collectives: per workload line and column (forward / input gradient / weight gradient), the collective's total
  time and the part not hidden by compute, as SimAI writes them to ncclFlowModel_EndToEnd.csv (microseconds,
  from rank 0's view). This is the CCT of each collective.
- flows: FCT slowdown (fct / standalone fct, both from fct.txt) by size bucket; with --flows the injected flows are
  split by their kind (kv, dispatch, combine) and the rest are "collective".
- links: bytes over the run on every switch-to-switch port (monitor/bw.csv, ports.csv); per switch, the busiest
  port's bytes over the mean of its ports that carried traffic (1 = balanced). Reported as max and mean over
  switches, which is the ECMP imbalance RC2 is about.
"""
import argparse
import collections
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from infer_metrics import ip_to_node, percentile  # noqa: E402

BUCKETS = [(0, 64 << 10, "<64KiB"), (64 << 10, 1 << 20, "64KiB-1MiB"), (1 << 20, 16 << 20, "1-16MiB"),
           (16 << 20, 1 << 62, ">16MiB")]


def summary(v):
    return dict(n=len(v), mean=sum(v) / len(v), p50=percentile(v, 50), p99=percentile(v, 99), max=max(v)) if v else dict(n=0)


def collectives(run):
    path = Path(run) / "ncclFlowModel_EndToEnd.csv"
    if not path.exists():
        return None
    rows = list(csv.reader(open(path)))
    head = next(i for i, r in enumerate(rows) if r and r[0] == "layer_name")
    res = []
    for r in rows[head + 1:]:
        if len(r) < 17 or r[0] == "layer_name" or r[0] == "SUM":
            continue
        for col, exp_i, tot_i in (("fwd", 5, 8), ("wg", 6, 11), ("ig", 7, 14)):
            total = float(r[tot_i])
            if total > 0:
                res.append(dict(line=r[0], column=col, total_us=total, exposed_us=float(r[exp_i])))
    return res


def flows(run, flows_dir=None):
    kind = {}
    if flows_dir:
        with open(Path(flows_dir) / "flows.csv") as f:
            for r in csv.DictReader(f):
                if int(r["size"]):
                    kind[(int(r["src"]), int(r["dst"]), int(r["sport"]))] = r["kind"]
    by = collections.defaultdict(list)
    with open(Path(run) / "fct.txt") as f:
        for line in f:
            sip, dip, sport, dport, size, start, dur, standalone = line.split()
            k = kind.get((ip_to_node(sip), ip_to_node(dip), int(sport)), "collective")
            slow = int(dur) / int(standalone)
            by[(k, "all")].append(slow)
            by[(k, next(name for lo, hi, name in BUCKETS if lo <= int(size) < hi))].append(slow)
    return {f"{k}/{b}": summary(v) for (k, b), v in sorted(by.items())}


def links(run):
    run = Path(run)
    if not (run / "monitor/bw.csv").exists():
        return None
    kinds = {}
    with open(run / "monitor/ports.csv") as f:
        for r in csv.DictReader(f):
            kinds[(int(r["node"]), int(r["port"]))] = r["kind"]
    meta = dict(l.strip().split(",", 1) for l in open(run / "monitor/meta.csv") if "," in l)
    interval_s = int(meta.get("bw_interval_ns", 10000)) * 1e-9
    total = collections.defaultdict(float)
    with open(run / "monitor/bw.csv") as f:
        next(f)
        for line in f:
            t, node, port, gbps = line.split(",")
            key = (int(node), int(port))
            if kinds.get(key) == "switch-switch":
                total[key] += float(gbps) * 1e9 / 8 * interval_s
    per_switch = collections.defaultdict(list)
    for (node, port), b in total.items():
        if b > 0:
            per_switch[node].append(b)
    ratios = [max(v) / (sum(v) / len(v)) for v in per_switch.values() if len(v) > 1]
    return dict(switches=len(ratios), max_over_mean_max=max(ratios) if ratios else None,
                max_over_mean_mean=sum(ratios) / len(ratios) if ratios else None)


def metrics(run, flows_dir=None):
    run = Path(run)
    meta = dict(l.strip().split(",", 1) for l in open(run / "monitor/meta.csv") if "," in l) if (run / "monitor/meta.csv").exists() else {}
    coll = collectives(run)
    by_col = None
    if coll:
        by_col = {c: dict(total_us=sum(x["total_us"] for x in coll if x["column"] == c),
                          exposed_us=sum(x["exposed_us"] for x in coll if x["column"] == c)) for c in ("fwd", "ig", "wg")}
    return dict(status=meta.get("status"), end_ns=int(meta["end_ns"]) if "end_ns" in meta else None,
                collectives_by_column=by_col, collectives=coll, flows=flows(run, flows_dir), links=links(run))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run")
    ap.add_argument("--flows", help="generator directory with flows.csv (infer_flows.py)")
    ap.add_argument("--json", help="also write the result here")
    a = ap.parse_args()
    m = metrics(a.run, a.flows)
    text = json.dumps({k: v for k, v in m.items() if k != "collectives"}, indent=1)
    print(text)
    if a.json:
        Path(a.json).write_text(json.dumps(m, indent=1) + "\n")


if __name__ == "__main__":
    main()
