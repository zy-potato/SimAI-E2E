#!/usr/bin/env python3
"""Read the monitor files of one run. Standard library only.

Rules for the sparse files (SimAI-runs/README.md has the column definitions):

qlen.csv   A queue keeps its value until its next row; no row yet means 0.
rate.csv   A QP keeps its rate until its next row; the QP ends at its FCT.
cnp.csv    Event log: one row per CNP received, cumulative per QP; sorted by time on load.
bw.csv     A row covers the interval ending at time_ns; no row means 0.
pfc.csv    Event log (1: pause, 0: resume); sorted by time on load.
ports.csv  Ports never written to qlen.csv/bw.csv were idle; use this file as the denominator.

Time-based statistics are only valid inside the sampled window, so use Window(run) rather
than the first and last row. load_meta() refuses runs that did not finish unless told otherwise.

    python3 SimAI-runs/analysis/monitor.py SimAI-runs/202611/1102-rc1-cc-baseline/dcqcn/s1
"""
import bisect
import csv
import os
import sys
from collections import defaultdict


def monitor_dir(run):
    path = os.path.join(run, "raw", "monitor")
    return path if os.path.isdir(path) else run


def _rows(run, name):
    with open(os.path.join(monitor_dir(run), name), newline="") as f:
        yield from csv.DictReader(f)


def load_meta(run, require_finished=True):
    meta = {r["key"]: r["value"] for r in _rows(run, "meta.csv")}
    if not meta:
        raise ValueError(f"{run}: meta.csv is empty, the simulator was killed before it finished")
    if require_finished and meta["status"] != "finished":
        raise ValueError(f"{run}: status is {meta['status']}, pass require_finished=False to read it anyway")
    return {k: (v if k == "status" else int(v)) for k, v in meta.items()}


class Window:
    """Time span covered by the samples of one monitor file: [start, end]."""

    def __init__(self, run, kind="qlen", require_finished=True):
        meta = load_meta(run, require_finished)
        self.start = meta["mon_start_ns"]
        self.end = meta[f"{kind}_last_tick_ns"]
        if self.end <= self.start:
            raise ValueError(f"{run}: no sampled time span for {kind}")


def load_ports(run):
    """{(node, port): dict(peer, peer_port, rate_bps, delay_ns, kind)}"""
    return {(int(r["node"]), int(r["port"])): {"peer": int(r["peer"]), "peer_port": int(r["peer_port"]),
                                               "rate_bps": int(r["rate_bps"]), "delay_ns": int(r["delay_ns"]),
                                               "kind": r["kind"]}
            for r in _rows(run, "ports.csv")}


def load_qlen(run):
    """{(node, port, queue): [(time_ns, qlen_bytes), ...]} in time order."""
    out = defaultdict(list)
    for r in _rows(run, "qlen.csv"):
        out[(int(r["node"]), int(r["port"]), int(r["queue"]))].append((int(r["time_ns"]), int(r["qlen_bytes"])))
    return dict(out)


def load_port_qlen(run):
    """{(node, port): [(time_ns, port_bytes), ...]}: all queues of a port added up."""
    out = defaultdict(dict)
    for r in _rows(run, "qlen.csv"):
        out[(int(r["node"]), int(r["port"]))][int(r["time_ns"])] = int(r["port_bytes"])
    return {k: sorted(v.items()) for k, v in out.items()}


def load_bw(run):
    """{(node, port): [(time_ns, bw_gbps), ...]}"""
    out = defaultdict(list)
    for r in _rows(run, "bw.csv"):
        out[(int(r["node"]), int(r["port"]))].append((int(r["time_ns"]), float(r["bw_gbps"])))
    return dict(out)


def _load_qp(run, name, column):
    out = defaultdict(list)
    for r in _rows(run, name):
        key = (int(r["src"]), int(r["dst"]), int(r["sport"]))
        out[key].append((int(r["time_ns"]), int(r[column])))
    return {k: sorted(v) for k, v in out.items()}


def load_rate(run):
    """{(src, dst, sport): [(time_ns, rate_bps), ...]}"""
    return _load_qp(run, "rate.csv", "rate_bps")


def load_cnp(run):
    """{(src, dst, sport): [(time_ns, cnp_total), ...]}"""
    return _load_qp(run, "cnp.csv", "cnp_total")


def load_pfc(run):
    """[(time_ns, node, node_type, port, type), ...] sorted by time."""
    rows = [tuple(int(r[k]) for k in ("time_ns", "node", "node_type", "port", "type")) for r in _rows(run, "pfc.csv")]
    return sorted(rows)


def value_at(steps, t, default=0):
    """Value of a step series at time t."""
    i = bisect.bisect_right(steps, (t, float("inf"))) - 1
    return steps[i][1] if i >= 0 else default


def segments(steps, start, end, default=0):
    """Yield (t0, t1, value) covering [start, end] without gaps."""
    t, v = start, value_at(steps, start, default)
    for ts, val in steps:
        if ts <= start:
            continue
        if ts >= end:
            break
        if val != v:
            yield t, ts, v
            t, v = ts, val
    if end > t:
        yield t, end, v


def queue_stats(steps, start, end, thresholds=()):
    """Statistics of one queue over [start, end]. Times are in ns, lengths in bytes."""
    peak = peak_t = area = busy_time = busy_periods = 0
    above = {th: 0 for th in thresholds}
    previous = 0
    for t0, t1, v in segments(steps, start, end):
        dt = t1 - t0
        area += v * dt
        if v > peak:
            peak, peak_t = v, t0
        if v > 0:
            busy_time += dt
            if previous == 0:
                busy_periods += 1
        for th in thresholds:
            if v > th:
                above[th] += dt
        previous = v
    return {"peak": peak, "peak_t": peak_t, "mean": area / (end - start), "busy_time": busy_time,
            "busy_periods": busy_periods, "above": above}


def time_percentile(steps, start, end, p):
    """Queue length that the queue stays at or below for p percent of the time."""
    weights = defaultdict(int)
    for t0, t1, v in segments(steps, start, end):
        weights[v] += t1 - t0
    target = (end - start) * p / 100
    seen = 0
    for v in sorted(weights):
        seen += weights[v]
        if seen >= target:
            return v
    return max(weights)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    run = sys.argv[1]
    try:
        meta = load_meta(run, require_finished=False)
    except ValueError as e:
        sys.exit(f"error: {e}")
    except FileNotFoundError:
        sys.exit(f"error: {run} is not a run; give a directory like <YYYYMM>/<MMDD>-<exp-id>/<case>/s1")
    print(f"status={meta['status']} end_ns={meta['end_ns']}")
    if meta["qlen_last_tick_ns"] <= meta["mon_start_ns"]:
        print("no sampled time span")
        return
    window = Window(run, require_finished=False)
    ports = load_ports(run)
    qlen = load_port_qlen(run)
    pfc = load_pfc(run)
    by_kind = defaultdict(list)
    for key, steps in qlen.items():
        by_kind[ports[key]["kind"]].append((queue_stats(steps, window.start, window.end), key))
    print(f"qlen window [{window.start}, {window.end}] ns; ports={len(ports)} active={len(qlen)}")
    print(f"{'kind':<20}{'ports':>7}{'active':>8}{'peak_bytes':>12}{'at_node:port':>15}{'max_mean':>12}")
    for kind in sorted({p["kind"] for p in ports.values()}):
        rows = by_kind.get(kind, [])
        total = sum(1 for p in ports.values() if p["kind"] == kind)
        if rows:
            best = max(rows, key=lambda r: r[0]["peak"])
            mean = max(r[0]["mean"] for r in rows)
            print(f"{kind:<20}{total:>7}{len(rows):>8}{best[0]['peak']:>12}"
                  f"{best[1][0]:>10}:{best[1][1]:<4}{mean:>12.0f}")
        else:
            print(f"{kind:<20}{total:>7}{0:>8}")
    rate = load_rate(run)
    cnp = load_cnp(run)
    print(f"qps_with_rate={len(rate)} qps_with_cnp={len(cnp)} "
          f"cnp_total={sum(v[-1][1] for v in cnp.values())} "
          f"pfc_pause={sum(1 for r in pfc if r[4] == 1)} pfc_resume={sum(1 for r in pfc if r[4] == 0)}")


if __name__ == "__main__":
    main()
