#!/usr/bin/env python3
"""Figures of the S5 problem reproduction from <out>/s5_cases.csv (written by s5.py report).

    ~/venvs/analysis/bin/python SimAI-runs/analysis/s5_figures.py [--out SimAI-runs/p0-done]

Needs matplotlib (installed in ~/venvs/analysis, not in the system Python). Bars are the mean over the SEEDs with the
95% confidence interval; colour = congestion control (fixed order DCQCN, TIMELY, HPCC; slots 1-3 of the dataviz
reference palette, which pass the colour-vision checks for all pairs).
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

CCS = ["dcqcn", "timely", "hpcc"]
COLOR = {"dcqcn": "#257de0", "timely": "#f47230", "hpcc": "#00b894"}
TEXT, GRID = "#191919", "#e5e5e5"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#999999", "axes.labelcolor": TEXT, "xtick.color": TEXT,
                     "ytick.color": TEXT, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False})


def legend(fig):
    """One legend row under the title, from the fixed CC colours (not from the bars, so a CC without data keeps its
    colour), outside the plots so it never covers a bar. Call before tight_layout(rect=TOP)."""
    fig.legend(handles=[Patch(color=COLOR[cc], label=cc.upper()) for cc in CCS], loc="upper center", ncol=len(CCS),
               bbox_to_anchor=(0.5, 0.93))


TOP = (0, 0, 1, 0.88)   # tight_layout area below the title and the legend row


def load(path):
    rows = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            rows[(r["exp_id"], r["case"])] = r
    return rows


def val(rows, exp, case, key, scale=1.0):
    r = rows.get((exp, case))
    if not r or not r.get(f"{key}_mean"):
        return None, None
    return float(r[f"{key}_mean"]) / scale, float(r[f"{key}_ci95"]) / scale


def grouped(ax, rows, exp, groups, key, scale=1.0, ylabel=""):
    """groups: [(label, case prefix)]; one bar per CC in each group (case = prefix-cc)."""
    w = 0.8 / len(CCS)
    for i, cc in enumerate(CCS):
        xs, ms, cis = [], [], []
        for j, (_, prefix) in enumerate(groups):
            m, ci = val(rows, exp, f"{prefix}-{cc}", key, scale)
            if m is not None:
                xs.append(j + (i - 1) * w); ms.append(m); cis.append(ci)
        ax.bar(xs, ms, w * 0.92, yerr=cis, color=COLOR[cc], label=cc.upper(), error_kw=dict(lw=0.8, capsize=2, ecolor="#555555"))
    ax.set_xticks(range(len(groups)), [g for g, _ in groups])
    ax.set_ylabel(ylabel)


def fig_problem1(rows, out):
    fig, axes = plt.subplots(2, 2, figsize=(9, 5.6))
    for col, (topo, ns, title) in enumerate((("ro51", (4, 8, 15), "T-RO51, same rail"), ("tor", (16, 32, 64), "T-ToR, cross rack"))):
        groups = [(f"N={n}", f"{topo}-n{n}-16m") for n in ns]
        grouped(axes[0][col], rows, "p0-s5-incast", groups, "makespan_over_ideal", ylabel="completion / ideal")
        axes[0][col].set_title(f"{title}, 16 MiB per sender", color=TEXT)
        grouped(axes[1][col], rows, "p0-s5-incast", groups, "peak_qlen_bytes", 1e6, ylabel="peak egress queue (MB)")
    legend(fig)
    fig.suptitle("Problem one: synchronized N-to-1 incast (mean of 5 SEEDs, 95% CI)", color=TEXT)
    fig.tight_layout(rect=TOP)
    fig.savefig(out / "problem1_incast.png", dpi=200)
    plt.close(fig)


def fig_problem2(rows, out):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, (wl, title) in zip(axes, (("trd", "TR-D (Llama 3 70B, DP rings)"), ("trm", "TR-M (DeepSeek-V3 MoE)"))):
        groups = [("T-RO51\nsingle path", f"{wl}-ro51"), ("T-ToR\nECMP", f"{wl}-tor-ecmp"), ("T-ToR\n4 QPs", f"{wl}-tor-qp4"),
                  ("T-ToR\nideal sport", f"{wl}-tor-ideal")]
        grouped(ax, rows, "p0-s5-train", groups, "end_ns", 1e6, ylabel="window (ms)")
        ax.set_title(title, color=TEXT)
    legend(fig)
    fig.suptitle("Problem two: ECMP collisions (mean of 5 SEEDs, 95% CI)", color=TEXT)
    fig.tight_layout(rect=TOP)
    fig.savefig(out / "problem2_ecmp.png", dpi=200)
    plt.close(fig)


def fig_problem3(rows, out):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    for ax, kind in zip(axes[:2], ("dispatch", "combine")):
        groups = [("mb2: no KV\nat dst", ("mb2-rr", f"{kind}_no_kv_at_dst_p99")), ("mb2: KV\nat dst", ("mb2-rr", f"{kind}_kv_at_dst_p99")),
                  ("mb1: no KV\nat dst", ("mb1-rr", f"{kind}_no_kv_at_dst_p99")), ("mb1: KV\nat dst", ("mb1-rr", f"{kind}_kv_at_dst_p99"))]
        w = 0.8 / len(CCS)
        for i, cc in enumerate(CCS):
            xs, ms, cis = [], [], []
            for j, (_, (prefix, key)) in enumerate(groups):
                m, ci = val(rows, "p0-s5-infer", f"{prefix}-{cc}", key)
                if m is not None:
                    xs.append(j + (i - 1) * w); ms.append(m); cis.append(ci)
            ax.bar(xs, ms, w * 0.92, yerr=cis, color=COLOR[cc], label=cc.upper(), error_kw=dict(lw=0.8, capsize=2, ecolor="#555555"))
        ax.set_xticks(range(len(groups)), [g for g, _ in groups])
        ax.set_ylabel("P99 FCT slowdown")
        ax.set_title(f"{kind} flows (NIC round robin)", color=TEXT)
    groups = [("mb2 decode\nonly", "mb2-decode"), ("mb2 +KV", "mb2-rr"), ("mb1 decode\nonly", "mb1-decode"), ("mb1 +KV", "mb1-rr")]
    grouped(axes[2], rows, "p0-s5-infer", groups, "tpot_ns_mean", 1e6, ylabel="TPOT (ms)")
    lo = [v for g in groups for cc in CCS for v in [val(rows, "p0-s5-infer", f"{g[1]}-{cc}", "tpot_ns_mean", 1e6)[0]] if v]
    if lo:
        axes[2].set_ylim(min(lo) * 0.97, max(lo) * 1.01)   # not a zero baseline: the differences are a few percent
    axes[2].set_title("TPOT (axis does not start at 0)", color=TEXT)
    legend(fig)
    fig.suptitle("Problem three: decode small flows behind KV cache flows (IN-128, load 0.8; mean of 5 SEEDs, 95% CI)", color=TEXT)
    fig.tight_layout(rect=TOP)
    fig.savefig(out / "problem3_infer.png", dpi=200)
    plt.close(fig)


def fig_mixed(rows, out):
    fig, ax = plt.subplots(figsize=(6, 3.4))
    groups = [("training\nalone", "train128"), ("MX-shared\nRR", "shared-rr"), ("MX-shared\nstatic prio", "shared-prio"),
              ("MX-shared\nByteSched.", "shared-bs"), ("MX-shared\nSincronia", "shared-sinc")]
    grouped(ax, rows, "p0-s5-mixed", groups, "train_end_ns", 1e6, ylabel="training window (ms)")
    legend(fig)
    fig.suptitle("Training and inference sharing NICs (mean of 5 SEEDs, 95% CI)", color=TEXT)
    fig.tight_layout(rect=TOP)
    fig.savefig(out / "mixed_shared.png", dpi=200)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "p0-done"))
    out = Path(ap.parse_args().out)
    rows = load(out / "s5_cases.csv")
    (out / "figures").mkdir(exist_ok=True)
    for f in (fig_problem1, fig_problem2, fig_problem3, fig_mixed):
        f(rows, out / "figures")
    print(f"wrote {out / 'figures'}")


if __name__ == "__main__":
    main()
