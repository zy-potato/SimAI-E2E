#!/usr/bin/env python3
"""Inference metrics of a run driven by infer_flows.py (docs/s3-workload.md S3.6).

    python3 SimAI-runs/analysis/infer_metrics.py <workload dir> <run dir>

The workload dir holds flows.csv and requests.csv from the generator; the run dir holds fct.txt. A flow is found in
fct.txt by (src, dst, sport); sports follow from the file order (flows.csv already lists them).

KV transfer: fct and slowdown (fct / standalone fct, the latter from fct.txt). TTFT = prefill end - arrival (analytic,
requests.csv) + KV transfer time, i.e. until the request can decode (docs/s3-workload.md 2: TTFT includes the KV
transfer). TPOT of decode GPU g at step k = E(g, k) - E(g, k-1), where E is the latest completion of the combine
flows into g at the last layer of step k (both micro-batches): the moment g holds all outputs of that step.
"""
import collections
import csv
import sys
from pathlib import Path


def ip_to_node(hexip):
    ip = int(hexip, 16) - 0x0b000001
    return (ip >> 16) * 256 + ((ip >> 8) & 0xff)


def read_fct(run):
    res = {}
    with open(Path(run) / "fct.txt") as f:
        for l in f:
            sip, dip, sport, dport, size, start, dur, standalone = l.split()
            res[(ip_to_node(sip), ip_to_node(dip), int(sport))] = (int(start), int(dur), int(standalone))
    return res


def percentile(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else float("nan")


def metrics(workload, run):
    workload = Path(workload)
    fct = read_fct(run)
    last_layer = None
    kv, comb = {}, collections.defaultdict(int)
    missing = 0
    with open(workload / "flows.csv") as f:
        rows = list(csv.DictReader(f))
    last_layer = max(int(r["layer"]) for r in rows if r["kind"] == "combine") if any(r["kind"] == "combine" for r in rows) else None
    for r in rows:
        if r["kind"] not in ("kv", "combine"):
            continue
        key = (int(r["src"]), int(r["dst"]), int(r["sport"]))
        if key not in fct:
            missing += 1
            continue
        start, dur, standalone = fct[key]
        if r["kind"] == "kv":
            kv[int(r["request"])] = (dur, standalone)
        elif int(r["layer"]) == last_layer:
            k = (int(r["dst"]), int(r["step"]))
            comb[k] = max(comb[k], start + dur)
    ttft, kv_fct, kv_slow = [], [], []
    with open(workload / "requests.csv") as f:
        for r in csv.DictReader(f):
            if int(r["request"]) in kv:
                dur, standalone = kv[int(r["request"])]
                kv_fct.append(dur)
                kv_slow.append(dur / standalone)
                ttft.append(int(r["prefill_end_ns"]) - int(r["arrival_ns"]) + dur)
    tpot = [comb[(g, k)] - comb[(g, k - 1)] for (g, k) in comb if (g, k - 1) in comb]
    summary = lambda v: dict(n=len(v), mean=sum(v) / len(v) if v else float("nan"), p50=percentile(v, 50),
                             p99=percentile(v, 99), max=max(v) if v else float("nan"))
    return dict(missing=missing, kv_fct_ns=summary(kv_fct), kv_slowdown=summary(kv_slow), ttft_ns=summary(ttft),
                tpot_ns=summary(tpot))


if __name__ == "__main__":
    import json
    print(json.dumps(metrics(sys.argv[1], sys.argv[2]), indent=1))
