#!/usr/bin/env python3
"""Figures of the S5 problem reproduction from <out>/s5_cases.csv.

    ~/venvs/analysis/bin/python SimAI-runs/analysis/s5_figures.py [--out SimAI-runs/p0-done]

Style:
- low-saturation colour + light hatch, readable in colour and B/W print
- white background, light horizontal grid, no top/right spines
- one shared legend under the suptitle
- vector PDF + 300 dpi PNG
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

CCS = ["dcqcn", "timely", "hpcc"]

# Low-saturation fill + light hatch:
# colour print is soft; B/W print is still distinguishable by hatch + gray level.
STYLE = {
    "dcqcn": dict(facecolor="#E8F1FB", edgecolor="#3B6FB6", hatch="//"),
    "timely": dict(facecolor="#FDEFE3", edgecolor="#C97A3D", hatch=".."),
    "hpcc":   dict(facecolor="#E7F4EA", edgecolor="#3F8F5A", hatch="xx"),
}

TEXT = "#202020"
REF = "#303030"   # reference marks (the ideal time)
GRID = "#EBEBEB"
EDGE = "#888888"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8.5,
    "axes.titlesize": 9.5,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "figure.titlesize": 10.5,
    "axes.edgecolor": EDGE,
    "axes.linewidth": 0.6,
    "axes.labelcolor": TEXT,
    "xtick.color": TEXT,
    "ytick.color": TEXT,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": GRID,
    "grid.linewidth": 0.5,
    "axes.axisbelow": True,
    "legend.frameon": False,
    "savefig.facecolor": "white",
    "savefig.edgecolor": "white",
    "hatch.linewidth": 0.25,
})

TOP = (0, 0, 1, 0.86)


def bar_kw(cc):
    return dict(
        color=STYLE[cc]["facecolor"],
        edgecolor=STYLE[cc]["edgecolor"],
        hatch=STYLE[cc]["hatch"],
        linewidth=0.45,
        error_kw=dict(lw=0.55, capsize=1.5, capthick=0.55, ecolor="#777777"),
    )


def legend(fig, ref_label=None):
    """Single shared legend under the suptitle; ref_label adds the reference mark drawn by grouped(ref=...)."""
    handles = [
        Patch(
            facecolor=STYLE[cc]["facecolor"],
            edgecolor=STYLE[cc]["edgecolor"],
            hatch=STYLE[cc]["hatch"],
            linewidth=0.45,
            label=cc.upper(),
        )
        for cc in CCS
    ]
    if ref_label:
        handles.append(Line2D([], [], color=REF, lw=0.9, ls=(0, (2, 1)), label=ref_label))
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=len(handles),
        bbox_to_anchor=(0.5, 0.94),
        handlelength=1.3,
        handleheight=0.8,
        columnspacing=1.5,
    )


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
    mean = float(r[f"{key}_mean"]) / scale
    ci_raw = r.get(f"{key}_ci95")
    ci = float(ci_raw) / scale if ci_raw not in (None, "") else 0.0
    return mean, ci


def grouped(ax, rows, exp, groups, key, scale=1.0, ylabel="", ref=None):
    """groups: [(label, case prefix)]; one bar per CC in each group. ref: a metric drawn as a dashed mark across
    each bar (the bar's own reference value, e.g. its ideal time)."""
    w = 0.8 / len(CCS)
    for i, cc in enumerate(CCS):
        xs, ms, cis = [], [], []
        for j, (_, prefix) in enumerate(groups):
            m, ci = val(rows, exp, f"{prefix}-{cc}", key, scale)
            if m is not None:
                xs.append(j + (i - 1) * w)
                ms.append(m)
                cis.append(ci)
                r, _ = val(rows, exp, f"{prefix}-{cc}", ref, scale) if ref else (None, None)
                if r is not None:
                    ax.hlines(r, xs[-1] - w * 0.5, xs[-1] + w * 0.5, colors=REF, lw=0.9, ls=(0, (2, 1)), zorder=3)
        ax.bar(
            xs,
            ms,
            w * 0.92,
            yerr=cis,
            label=cc.upper(),
            **bar_kw(cc),
        )
    ax.set_xticks(range(len(groups)), [g for g, _ in groups])
    ax.set_ylabel(ylabel)


def save(fig, out, name):
    # no CreationDate: a rebuild with the same data gives the same bytes (git stays clean)
    fig.savefig(out / f"{name}.pdf", format="pdf", bbox_inches="tight", metadata={"CreationDate": None})
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight")


def fig_problem1(rows, out):
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.2))
    for col, (topo, ns, title) in enumerate((
        ("ro51", (4, 8, 15), "T-RO51, same rail"),
        ("tor", (16, 32, 64), "T-ToR, cross rack"),
    )):
        groups = [(f"N={n}", f"{topo}-n{n}-16m") for n in ns]
        grouped(
            axes[0][col], rows, "p0-s5-incast", groups,
            "makespan_ns", 1e6, ylabel="completion time (ms)", ref="ideal_ns",
        )
        axes[0][col].set_title(f"{title}, 16 MiB per sender", color=TEXT)
        grouped(
            axes[1][col], rows, "p0-s5-incast", groups,
            "peak_qlen_bytes", 1e6, ylabel="peak egress queue (MB)",
        )
    legend(fig, "ideal (line rate, headers incl.)")
    fig.suptitle(
        "Problem one: synchronized N-to-1 incast (mean of 5 SEEDs, 95% CI)",
        color=TEXT,
    )
    fig.tight_layout(rect=TOP)
    save(fig, out, "problem1_incast")
    plt.close(fig)


def fig_problem2(rows, out):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))
    for ax, (wl, title) in zip(axes, (
        ("trd", "TR-D (Llama 3 70B, DP rings)"),
        ("trm", "TR-M (DeepSeek-V3 MoE)"),
    )):
        groups = [
            ("T-RO51\nsingle path", f"{wl}-ro51"),
            ("T-ToR\nECMP", f"{wl}-tor-ecmp"),
            ("T-ToR\n4 QPs", f"{wl}-tor-qp4"),
            ("T-ToR\nideal sport", f"{wl}-tor-ideal"),
        ]
        grouped(ax, rows, "p0-s5-train", groups, "end_ns", 1e6, ylabel="window (ms)")
        ax.set_title(title, color=TEXT)
    legend(fig)
    fig.suptitle(
        "Problem two: ECMP collisions (mean of 5 SEEDs, 95% CI)",
        color=TEXT,
    )
    fig.tight_layout(rect=TOP)
    save(fig, out, "problem2_ecmp")
    plt.close(fig)


def fig_problem3(rows, out):
    fig, axes = plt.subplots(1, 3, figsize=(7.5, 2.9))

    for ax, kind in zip(axes[:2], ("dispatch", "combine")):
        groups = [
            ("mb2: no KV\nat dst", ("mb2-rr", f"{kind}_no_kv_at_dst_p99")),
            ("mb2: KV\nat dst", ("mb2-rr", f"{kind}_kv_at_dst_p99")),
            ("mb1: no KV\nat dst", ("mb1-rr", f"{kind}_no_kv_at_dst_p99")),
            ("mb1: KV\nat dst", ("mb1-rr", f"{kind}_kv_at_dst_p99")),
        ]
        w = 0.8 / len(CCS)
        for i, cc in enumerate(CCS):
            xs, ms, cis = [], [], []
            for j, (_, (prefix, key)) in enumerate(groups):
                m, ci = val(rows, "p0-s5-infer", f"{prefix}-{cc}", key)
                if m is not None:
                    xs.append(j + (i - 1) * w)
                    ms.append(m)
                    cis.append(ci)
            ax.bar(
                xs,
                ms,
                w * 0.92,
                yerr=cis,
                label=cc.upper(),
                **bar_kw(cc),
            )
        ax.set_xticks(range(len(groups)), [g for g, _ in groups])
        ax.set_ylabel("P99 FCT slowdown")
        ax.set_title(f"{kind} flows (NIC round robin)", color=TEXT)

    groups = [
        ("mb2 decode\nonly", "mb2-decode"),
        ("mb2 +KV", "mb2-rr"),
        ("mb1 decode\nonly", "mb1-decode"),
        ("mb1 +KV", "mb1-rr"),
    ]
    grouped(axes[2], rows, "p0-s5-infer", groups, "tpot_ns_mean", 1e6, ylabel="TPOT (ms)")
    lo = [
        v
        for g in groups
        for cc in CCS
        for v in [val(rows, "p0-s5-infer", f"{g[1]}-{cc}", "tpot_ns_mean", 1e6)[0]]
        if v
    ]
    if lo:
        axes[2].set_ylim(min(lo) * 0.97, max(lo) * 1.01)
    axes[2].set_title("TPOT (axis does not start at 0)", color=TEXT)

    legend(fig)
    fig.suptitle(
        "Problem three: decode small flows behind KV cache flows "
        "(IN-128, load 0.8; mean of 5 SEEDs, 95% CI)",
        color=TEXT,
    )
    fig.tight_layout(rect=TOP)
    save(fig, out, "problem3_infer")
    plt.close(fig)


def fig_mixed(rows, out):
    fig, ax = plt.subplots(figsize=(6.0, 3.0))
    groups = [
        ("training\nalone", "train128"),
        ("MX-shared\nRR", "shared-rr"),
        ("MX-shared\nstatic prio", "shared-prio"),
        ("MX-shared\nByteSched.", "shared-bs"),
        ("MX-shared\nSincronia", "shared-sinc"),
    ]
    grouped(ax, rows, "p0-s5-mixed", groups, "train_end_ns", 1e6, ylabel="training window (ms)")
    legend(fig)
    fig.suptitle(
        "Training and inference sharing NICs (mean of 5 SEEDs, 95% CI)",
        color=TEXT,
    )
    fig.tight_layout(rect=TOP)
    save(fig, out, "mixed_shared")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "p0-done"))
    out = Path(ap.parse_args().out)
    rows = load(out / "s5_cases.csv")
    (out / "figures").mkdir(exist_ok=True)
    for f in (fig_problem1, fig_problem2, fig_problem3, fig_mixed):
        f(rows, out / "figures")
    print(f"wrote {out / 'figures'} (PDF + PNG @ 300 dpi)")


if __name__ == "__main__":
    main()