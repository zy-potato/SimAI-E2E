#!/usr/bin/env python3
"""S5 baseline matrix: per-run metrics and the reproduction of problems one, two and three (docs/s5-matrix.md).

    python3 SimAI-runs/analysis/s5.py metrics [--force] [<batch dir> ...]
    python3 SimAI-runs/analysis/s5.py report [--out SimAI-runs/p0-done] [<batch dir> ...]
    bash SimAI-runs/analysis/s5_reproduce.sh            # both, then the figures (needs ~/venvs/analysis)

Without batch dirs, the latest batch of each S5 experiment (SimAI-runs/*/*-p0-s5-*) is used.

metrics: for every finished run s<N>/ of the batches, read raw/ and write s<N>/summary.json (tracked in git, so the
    report can be rebuilt without the raw data). Existing summaries are kept unless --force.
report: per case, the mean and 95% confidence interval over the SEEDs of each scalar metric -> <out>/s5_cases.csv,
    and the tables of the three problems -> <out>/problems.md; figures by s5_figures.py.

Per-run metrics (all times in ns unless the name says otherwise):
- every run: status, end_ns, pfc_pauses (PFC pause frames received by any node), cnps, peak_qlen_bytes (largest
  switch egress queue sampled), link imbalance (metrics.links: busiest switch-to-switch port over the mean, per
  switch: max and mean over switches), train_end_ns (last completion of a collective flow) and the collective time
  per column (metrics.collectives: total and exposed, us).
- incast (p0-s5-incast): makespan_ns, ideal_ns (the line-rate lower bound, headers included) and
  makespan_over_ideal. ideal = base RTT - one packet's serialization + N x one flow's bytes on the wire x 8 /
  receiver's line rate, where the bytes on the wire are the payload plus, per 4096 B packet, 52 B of headers and the
  INT space of the CC (DCQCN 0, TIMELY 8, HPCC 42 B: 4148 / 4156 / 4190 B per packet), and the base RTT (2 x one-way
  delay + one 4096 B packet's serialization per hop) is recovered from fct.txt's standalone column (entry.h qp_finish:
  base RTT + the flow's bytes with headers but without INT x 8 / bottleneck). The receiver's link serializes the last
  packet within the N flows' bytes, so the base RTT's share for that hop is taken out: a strict lower bound
  (TIMELY, N = 4, 4 MiB reaches it within 5 ns). Up to 2026-12-17 the ideal was the standalone time + (N - 1) x
  payload x 8 / line rate: it left out the headers of N - 1 flows (0.9-2.3% low), so the ratio did not go below
  1.011 (docs/s5-matrix.md 9.1).
  Report times as the actual ms with the ideal in parentheses; the ratio is kept only as a field.
- injected inference flows (flow_file with flows.csv beside it): infer_metrics (TPOT, KV transfer, TTFT) and the
  FCT slowdown of dispatch/combine flows grouped by whether their destination GPU was receiving a KV flow at the
  same time (docs/s5-matrix.md 6.2).
"""
import argparse
import collections
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE.parent
sys.path.insert(0, str(HERE))
import metrics as M  # noqa: E402
import infer_metrics as IM  # noqa: E402
from infer_metrics import ip_to_node, percentile  # noqa: E402

EXPS = ["p0-s5-incast", "p0-s5-train", "p0-s5-infer", "p0-s5-mixed", "p0-s5-inferkv"]
LINE_BPS = 400e9
# Bytes per data packet besides the payload (CustomHeader::GetStaticWholeHeaderSize without INT: PPP 14, IPv4 20,
# UDP 8, pg 2, seq 8) and the INT space SimpleSeqTsHeader adds per CC_MODE (common.h: 3 NORMAL 5 x 8 + 2, 7 TS 8).
HEADER_BYTES = 52
INT_BYTES = {3: 42, 7: 8}
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def latest_batches():
    res = []
    for e in EXPS:
        found = sorted(RUNS.glob(f"2*/*-{e}"), key=lambda p: (p.parent.name, p.name))
        found = [p for p in found if p.name.split("-", 1)[1] == e]
        if found:
            res.append(found[-1])
    return res


def read_rows(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def summ(v):
    v = list(v)
    return dict(n=len(v), mean=sum(v) / len(v), p50=percentile(v, 50), p99=percentile(v, 99), max=max(v)) if v else dict(n=0)


def kv_overlap(gen, raw):
    """dispatch/combine slowdowns split by whether the destination GPU was receiving a KV flow meanwhile."""
    kind = {}
    for r in read_rows(gen / "flows.csv"):
        if int(r["size"]):
            kind[(int(r["src"]), int(r["dst"]), int(r["sport"]))] = r["kind"]
    fl = []
    with open(raw / "fct.txt") as f:
        for line in f:
            sip, dip, sport, dport, size, start, dur, sa = line.split()
            s, d = ip_to_node(sip), ip_to_node(dip)
            fl.append((kind.get((s, d, int(sport)), "collective"), d, int(start), int(start) + int(dur), int(dur) / int(sa)))
    kv_in = collections.defaultdict(list)
    for k, d, a, b, _ in fl:
        if k == "kv":
            kv_in[d].append((a, b))
    for v in kv_in.values():
        v.sort()
    res = collections.defaultdict(list)
    for k, d, a, b, sl in fl:
        if k in ("dispatch", "combine"):
            hit = any(x < b and a < y for x, y in kv_in.get(d, ()))
            res[f"{k}/{'kv_at_dst' if hit else 'no_kv_at_dst'}"].append(sl)
    return {k: summ(v) for k, v in sorted(res.items())}


def run_metrics(run):
    raw = run / "raw"
    man = json.loads((run / "manifest.json").read_text())
    mon = raw / "monitor"
    meta = dict(l.strip().split(",", 1) for l in open(mon / "meta.csv") if "," in l) if (mon / "meta.csv").exists() else {}
    out = dict(run_id=man["run_id"], exp_id=man["exp_id"], case=man["case"], seed=man["seed"],
               status=meta.get("status"), end_ns=int(meta["end_ns"]) if "end_ns" in meta else None)
    if out["status"] != "finished":
        return out
    out["pfc_pauses"] = sum(1 for r in read_rows(mon / "pfc.csv") if r["type"] == "1")
    out["cnps"] = sum(1 for _ in open(mon / "cnp.csv")) - 1
    kinds = {(int(r["node"]), int(r["port"])): r["kind"] for r in read_rows(mon / "ports.csv")}
    peak = 0
    with open(mon / "qlen.csv") as f:
        next(f)
        for line in f:
            t, node, port, q, qlen, _ = line.split(",")
            if kinds.get((int(node), int(port)), "").startswith("switch") and int(qlen) > peak:
                peak = int(qlen)
    out["peak_qlen_bytes"] = peak
    out["links"] = M.links(raw)
    coll = M.collectives(raw)
    if coll:
        out["collectives_by_column"] = {c: dict(total_us=sum(x["total_us"] for x in coll if x["column"] == c),
                                                exposed_us=sum(x["exposed_us"] for x in coll if x["column"] == c))
                                        for c in ("fwd", "ig", "wg")}
    flow_file = man.get("flow_file")
    gen = Path(flow_file).parent if flow_file else None
    has_kinds = gen is not None and (gen / "flows.csv").exists()
    if has_kinds:
        injected = set()
        for r in read_rows(gen / "flows.csv"):
            if int(r["size"]):
                injected.add((int(r["src"]), int(r["dst"]), int(r["sport"])))
    train_end, fct = 0, []
    with open(raw / "fct.txt") as f:
        for line in f:
            sip, dip, sport, dport, size, start, dur, sa = line.split()
            key = (ip_to_node(sip), ip_to_node(dip), int(sport))
            fct.append((key, int(size), int(start), int(dur), int(sa)))
            if coll and not (has_kinds and key in injected) and not (flow_file and not has_kinds):
                train_end = max(train_end, int(start) + int(dur))
    if coll:
        out["train_end_ns"] = train_end
    if man["exp_id"] == "p0-s5-incast":
        conf = dict(l.split(None, 1) for l in open(run / "run.conf") if len(l.split()) >= 2)
        mtu, cc_mode = int(conf["PACKET_PAYLOAD_SIZE"]), int(conf["CC_MODE"])
        n = len(fct)
        size = fct[0][1]
        assert all(x[1] == size for x in fct)
        pkts = (size - 1) // mtu + 1
        # the inverse of the standalone column (integer division as in entry.h) gives each flow's base RTT
        base_rtt = min(x[4] - (size + pkts * HEADER_BYTES) * 8_000_000_000 // int(LINE_BPS) for x in fct)
        wire = size + pkts * (HEADER_BYTES + INT_BYTES.get(cc_mode, 0))
        ideal = base_rtt + (n * wire - mtu) * 8 / LINE_BPS * 1e9
        out["n"], out["size_bytes"], out["wire_bytes"], out["base_rtt_ns"] = n, size, wire, base_rtt
        out["makespan_ns"] = max(x[2] + x[3] for x in fct) - min(x[2] for x in fct)
        out["ideal_ns"] = ideal
        out["makespan_over_ideal"] = out["makespan_ns"] / ideal
    if has_kinds:
        out["flows"] = M.flows(raw, gen)
        im = IM.metrics(gen, raw)
        out["infer"] = {k: v for k, v in im.items() if isinstance(v, dict)}
        out["kv_overlap"] = kv_overlap(gen, raw)
    return out


def cmd_metrics(args):
    batches = args.batches or latest_batches()
    for b in batches:
        for run in sorted(Path(b).glob("*/s*")):
            if not (run / "manifest.json").exists() or ".old-" in run.name:
                continue
            if json.loads((run / "manifest.json").read_text()).get("status") in ("prepared", "running"):
                continue   # not ended yet: a summary now would be kept and never recomputed
            target = run / "summary.json"
            if target.exists() and not args.force:
                continue
            try:
                res = run_metrics(run)
            except FileNotFoundError as e:
                res = dict(run_id=str(run.relative_to(RUNS)), status="missing", error=str(e))
            target.write_text(json.dumps(res, indent=1) + "\n")
            print(f"{res.get('run_id')}: {res.get('status')}", flush=True)


# ---- report
def scalars(s):
    """The scalar metrics of one summary as name -> value."""
    v = {}
    for k in ("end_ns", "pfc_pauses", "cnps", "peak_qlen_bytes", "train_end_ns", "makespan_ns", "ideal_ns",
              "makespan_over_ideal"):
        if s.get(k) is not None:
            v[k] = s[k]
    if s.get("links"):
        v["link_max_over_mean"] = s["links"].get("max_over_mean_max")
        v["link_mean_over_mean"] = s["links"].get("max_over_mean_mean")
    for c, x in (s.get("collectives_by_column") or {}).items():
        v[f"coll_{c}_total_us"], v[f"coll_{c}_exposed_us"] = x["total_us"], x["exposed_us"]
    for k in ("tpot_ns", "kv_fct_ns", "kv_slowdown", "ttft_ns"):
        x = (s.get("infer") or {}).get(k)
        if x and x.get("n"):
            v[f"{k}_mean"], v[f"{k}_p99"] = x["mean"], x["p99"]
    for k, x in (s.get("kv_overlap") or {}).items():
        if x.get("n"):
            v[f"{k.replace('/', '_')}_mean"], v[f"{k.replace('/', '_')}_p99"] = x["mean"], x["p99"]
            v[f"{k.replace('/', '_')}_n"] = x["n"]
    for k in ("dispatch/all", "combine/all", "kv/all", "collective/all"):
        x = (s.get("flows") or {}).get(k)
        if x and x.get("n"):
            v[f"slow_{k.split('/')[0]}_mean"], v[f"slow_{k.split('/')[0]}_p99"] = x["mean"], x["p99"]
    return {k: x for k, x in v.items() if x is not None}


def mean_ci(vals):
    n = len(vals)
    m = sum(vals) / n
    if n < 2:
        return m, 0.0
    sd = math.sqrt(sum((x - m) ** 2 for x in vals) / (n - 1))
    return m, T95.get(n - 1, 1.96) * sd / math.sqrt(n)


def load_cases(batches):
    cases = collections.defaultdict(list)   # (exp, case) -> [summary]
    for b in batches:
        for p in sorted(Path(b).glob("*/s*/summary.json")):
            s = json.loads(p.read_text())
            if s.get("status") == "finished":
                cases[(s["exp_id"], s["case"])].append(s)
    return cases


def aggregate(cases):
    agg = {}
    for key, runs in cases.items():
        per = collections.defaultdict(list)
        for s in runs:
            for k, x in scalars(s).items():
                per[k].append(x)
        agg[key] = {k: (*mean_ci(v), len(v)) for k, v in per.items()}
        agg[key]["_runs"] = len(runs)
    return agg


def fmt(x, scale=1.0, nd=2):
    if x is None:
        return "—"
    m, ci, n = x
    return f"{m / scale:.{nd}f} ± {ci / scale:.{nd}f}"


def problems_md(agg):
    g = lambda e, c, k: agg.get((e, c), {}).get(k)
    L = ["# S5：问题复现（由 `SimAI-runs/analysis/s5.py report` 生成，不要手改）", "",
         "每格为 5 个 SEED 的均值 ± 95% 置信区间半宽（t 分布）。", ""]
    L += ["## 问题一：同步启动的 Incast（p0-s5-incast）", "",
          "完成时间为实际时间；括号内的理想时间是含包头的线速下界（基线 RTT − 一个包的串行化 + N × 每流线上字节 × 8 / 400 Gbps，"
          "每 4096 B 包的线上字节 DCQCN 4148、TIMELY 4156、HPCC 4190），只作参考。", "",
          "| 拓扑 | N | 每流 | CC | 完成时间 (ms) | 队列峰值 (MB) | PFC 暂停帧 | CNP |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for topo, ns in (("ro51", (4, 8, 15)), ("tor", (16, 32, 64))):
        for n in ns:
            for size in (4, 16):
                for cc in ("dcqcn", "timely", "hpcc"):
                    c = f"{topo}-n{n}-{size}m-{cc}"
                    if ("p0-s5-incast", c) not in agg:
                        continue
                    e = "p0-s5-incast"
                    ideal = g(e, c, "ideal_ns")
                    L.append(f"| {topo} | {n} | {size} MiB | {cc} | {fmt(g(e, c, 'makespan_ns'), 1e6, 3)}"
                             f"（理想 {ideal[0] / 1e6:.3f}） | "
                             f"{fmt(g(e, c, 'peak_qlen_bytes'), 1e6)} | {fmt(g(e, c, 'pfc_pauses'), 1, 0)} | {fmt(g(e, c, 'cnps'), 1, 0)} |")
    L += ["", "TR-M（DeepEP All-to-All）：", "", "| 拓扑 | CC | 窗口 (ms) | 队列峰值 (MB) | PFC 暂停帧 |", "| --- | --- | --- | --- | --- |"]
    for topo in ("ro51", "tor-ecmp"):
        for cc in ("dcqcn", "timely", "hpcc"):
            c = f"trm-{topo}-{cc}"
            L.append(f"| {topo} | {cc} | {fmt(g('p0-s5-train', c, 'end_ns'), 1e6)} | {fmt(g('p0-s5-train', c, 'peak_qlen_bytes'), 1e6)} | "
                     f"{fmt(g('p0-s5-train', c, 'pfc_pauses'), 1, 0)} |")
    L += ["", "## 问题二：ECMP 冲突（p0-s5-train）", "",
          "| 负载 | CC | 单一路径 T-RO51 (ms) | T-ToR ECMP | 4 QP | 理想 sport | ECMP / 单一路径 | ECMP 链路不均衡（最大） |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for wl in ("trd", "trm"):
        for cc in ("dcqcn", "timely", "hpcc"):
            e = "p0-s5-train"
            ref, ecmp = g(e, f"{wl}-ro51-{cc}", "end_ns"), g(e, f"{wl}-tor-ecmp-{cc}", "end_ns")
            ratio = f"{ecmp[0] / ref[0]:.2f}" if ref and ecmp else "—"
            L.append(f"| {wl} | {cc} | {fmt(ref, 1e6)} | {fmt(ecmp, 1e6)} | {fmt(g(e, f'{wl}-tor-qp4-{cc}', 'end_ns'), 1e6)} | "
                     f"{fmt(g(e, f'{wl}-tor-ideal-{cc}', 'end_ns'), 1e6)} | {ratio} | {fmt(g(e, f'{wl}-tor-ecmp-{cc}', 'link_max_over_mean'))} |")
    L += ["", "## 问题三：大小流冲突（p0-s5-infer）", "",
          "部署：mb2 双微批，mb1 不重叠（p0-s5-infer）；ch 不重叠且前缀缓存命中 0.563（p0-s5-inferkv）。", "",
          "| 部署 | 基线 | CC | TPOT 均值 (ms) | TPOT P99 (ms) | 分发 P99：目的无 KV / 有 KV | 合并 P99：无 KV / 有 KV | KV 减速比均值 |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for mb, e in (("mb2", "p0-s5-infer"), ("mb1", "p0-s5-infer"), ("ch", "p0-s5-inferkv")):
        for b in ("decode", "rr", "prio", "bs", "sinc"):
            for cc in ("dcqcn", "timely", "hpcc"):
                c = f"{mb}-{b}-{cc}"
                if (e, c) not in agg:
                    continue
                L.append(f"| {mb} | {b} | {cc} | {fmt(g(e, c, 'tpot_ns_mean'), 1e6, 3)} | {fmt(g(e, c, 'tpot_ns_p99'), 1e6, 3)} | "
                         f"{fmt(g(e, c, 'dispatch_no_kv_at_dst_p99'))} / {fmt(g(e, c, 'dispatch_kv_at_dst_p99'))} | "
                         f"{fmt(g(e, c, 'combine_no_kv_at_dst_p99'))} / {fmt(g(e, c, 'combine_kv_at_dst_p99'))} | {fmt(g(e, c, 'kv_slowdown_mean'))} |")
    L += ["", "## 训推混合（p0-s5-mixed）", "",
          "| 场景 | 基线 | CC | 训练结束 (ms) | 权重梯度通信 总 / 未掩盖 (ms) | TPOT 均值 (ms) |", "| --- | --- | --- | --- | --- | --- |"]
    for sc in ("train128", "shared", "train64", "sep", "sep-inferonly"):
        for b in (("",) if sc in ("train128", "train64", "sep-inferonly") else ("rr", "prio", "bs", "sinc")):
            for cc in ("dcqcn", "timely", "hpcc"):
                c, e = f"{sc}{'-' + b if b else ''}-{cc}", "p0-s5-mixed"
                if (e, c) not in agg:
                    continue
                L.append(f"| {sc} | {b or '—'} | {cc} | {fmt(g(e, c, 'train_end_ns'), 1e6)} | {fmt(g(e, c, 'coll_wg_total_us'), 1e3)} / "
                         f"{fmt(g(e, c, 'coll_wg_exposed_us'), 1e3)} | {fmt(g(e, c, 'tpot_ns_mean'), 1e6, 3)} |")
    return "\n".join(L) + "\n"


def cmd_report(args):
    batches = args.batches or latest_batches()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    agg = aggregate(load_cases(batches))
    keys = sorted({k for v in agg.values() for k in v if not k.startswith("_")})
    with open(out / "s5_cases.csv", "w") as f:
        f.write("exp_id,case,runs," + ",".join(f"{k}_mean,{k}_ci95" for k in keys) + "\n")
        for (e, c), v in sorted(agg.items()):
            f.write(f"{e},{c},{v['_runs']}," + ",".join(f"{v[k][0]:.6g},{v[k][1]:.6g}" if k in v else "," for k in keys) + "\n")
    (out / "problems.md").write_text(problems_md(agg))
    rel = lambda b: str(Path(b).resolve().relative_to(RUNS)) if Path(b).resolve().is_relative_to(RUNS) else str(b)
    (out / "batches.txt").write_text("\n".join(rel(b) for b in batches) + "\n")
    print(f"wrote {out / 's5_cases.csv'}, {out / 'problems.md'} ({len(agg)} cases from {len(batches)} batches)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("metrics")
    m.add_argument("batches", nargs="*", type=Path)
    m.add_argument("--force", action="store_true")
    r = sub.add_parser("report")
    r.add_argument("batches", nargs="*", type=Path)
    r.add_argument("--out", default=str(RUNS / "p0-done"))
    a = ap.parse_args()
    (cmd_metrics if a.cmd == "metrics" else cmd_report)(a)


if __name__ == "__main__":
    main()
