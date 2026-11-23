#!/usr/bin/env python3
"""Make the final report figures from the simulator's summary.json files.

Figure 1  fig_policy_comparison.{png,pdf}
  (a) Steady-state DRAM traffic of each adaptive policy relative to the best fixed
      CTC allocation, per workload (baseline configuration) plus the geometric mean
      (without SpMV, whose oracle gain is the L2 capacity-cliff artifact).
      Bars below 0 mean less traffic than best fixed.
  (b) Trial-order sensitivity: |forward - reverse| difference in traffic, in
      percentage points of best fixed. 0 means the pick does not depend on order.

Figure 2  fig_robustness.{png,pdf}
  One panel per workload (two columns when there are more than four): Ours (forward),
  Ours-SWP and the oracle relative to best fixed, in every robustness configuration
  (DRAM-cache size, write-fetch, L2 size).

Figure 3  fig_cacheway.{png,pdf}
  PageRank with an 8 MiB L2 at 8, 16 and 32 ways (equal capacity): every adaptive
  policy relative to best fixed.

Figure 4  fig_all_in_one.{png,pdf}
  Everything in one heatmap: one row per workload and configuration (robustness
  configurations, plus PageRank's 8- and 32-way cache-way runs), one column per policy,
  each cell the steady-state traffic relative to best fixed. Blue = less traffic,
  orange = more; colours saturate at +/-10% and every cell prints its true value.

Every plotted number is also written to figures_data.csv and figures_data.md (the
table view of the figures), and report_tables.md collects the report's result tables
(baseline, PageRank robustness, cache-way, robustness summary, re-profiling runs),
all generated from the same summary.json files so the report's numbers stay consistent. Values outside the axis range are clipped and labelled
with their true value.

Usage (from the repository root, after the experiments have run):
  env -u LD_LIBRARY_PATH python3 tools/make_figures.py
Workloads or configurations whose summary.json is missing are skipped with a note.
"""
import argparse
import csv
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RESULTS = os.path.join(ROOT, "simulator", "results", "robustness")
CACHEWAY = os.path.join(ROOT, "simulator", "results", "cacheway")
POLICYDIR = os.path.join(ROOT, "simulator", "results", "policy")

WORKLOADS = [("pagerank", "PageRank"), ("coloring", "Graph coloring"), ("gnn", "GNN"), ("spmv", "SpMV"),
             ("jacobi", "Jacobi"), ("bfs", "BFS"), ("atax", "ATAX"),
             ("cc", "Conn. components"), ("cf", "Collab. filtering")]
# The geometric mean leaves out SpMV: its oracle gain is the L2 capacity-cliff artifact (flush-only control).
GMEAN_EXCLUDE = {"spmv"}
CONFIGS = {
    "pagerank": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-4MiB", "L2-16MiB"],
    "spmv": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB"],
    "jacobi": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB"],
    "bfs": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB", "L2-8MiB"],
    "coloring": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB", "L2-8MiB"],
    "gnn": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB", "L2-8MiB"],
    "atax": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB", "L2-8MiB"],
    "cc": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB", "L2-8MiB"],
    "cf": ["baseline", "dc-25%", "dc-50%", "write-fetch", "L2-2MiB", "L2-8MiB"],
}
CONFIG_LABEL = {"baseline": "base", "dc-25%": "DC 25%", "dc-50%": "DC 50%", "write-fetch": "wr-fetch",
                "L2-2MiB": "L2 2M", "L2-4MiB": "L2 4M", "L2-8MiB": "L2 8M", "L2-16MiB": "L2 16M"}

# Policies in fixed order; colours follow the policy, never its rank (validated
# categorical palette, light mode, slots 1-5; adjacent-pair CVD and normal-vision checks pass).
POLICIES = [
    ("Ours", "Ours, original (fwd)", "#2a78d6"),
    ("Ours (reverse trials)", "Ours, original (rev)", "#eb6834"),
    ("Ours-SW", "Ours-SW", "#1baf7a"),
    ("Ours-SWP", "Ours-SWP (proposed)", "#eda100"),
    ("Per-kernel oracle", "Per-kernel oracle", "#e87ba4"),
]
ORDER_PAIRS = [("Ours", "Ours (reverse trials)", "Ours, original"),
               ("Ours-SW", "Ours-SW (reverse)", "Ours-SW"),
               ("Ours-SWP", "Ours-SWP (reverse)", "Ours-SWP (proposed)")]
ORDER_COLORS = {"Ours, original": "#2a78d6", "Ours-SW": "#1baf7a", "Ours-SWP (proposed)": "#eda100"}

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
YLIM = (-10.0, 20.0)       # % vs best fixed shown on the axis; outside values are clipped and labelled


def load_path(path):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return {r["policy"]: r for r in json.load(f)["rows"]}


def load(workload, config):
    path = os.path.join(RESULTS, workload, config, "summary.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        rows = {r["policy"]: r for r in json.load(f)["rows"]}
    return rows


def rel(rows, policy):
    """Steady-state traffic of `policy` relative to best fixed, in percent (negative = less traffic)."""
    bf = rows["Best fixed"]["steady_dram_B"]
    if policy not in rows or bf == 0:
        return None
    return 100.0 * (rows[policy]["steady_dram_B"] - bf) / bf


def style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def bars(ax, groups, series, ylim):
    """Grouped bars from a zero baseline. series: [(label, colour, [value or None per group])]."""
    n = len(series)
    width = min(0.8 / n, 0.16)
    for j, (label, colour, vals) in enumerate(series):
        for i, v in enumerate(vals):
            if v is None:
                continue
            x = i + (j - (n - 1) / 2) * width
            shown = max(ylim[0], min(ylim[1], v))
            ax.bar(x, shown, width=width * 0.92, color=colour, edgecolor=SURFACE, linewidth=0.8,
                   label=label if i == 0 else None)
            if shown != v:     # clipped: print the true value just inside the clipped end, staggered per series
                step = 9 * (j % 2)
                ax.annotate("%+.0f%%" % v, (x, shown), xytext=(0, -9 - step if v > 0 else 3 + step),
                            textcoords="offset points", ha="center", fontsize=7, color=INK,
                            bbox=dict(boxstyle="round,pad=0.15", fc=SURFACE, ec="none"))
    ax.axhline(0, color=INK2, linewidth=1.0)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(groups, color=INK, fontsize=9.5)
    ax.set_ylim(*ylim)


def gmean_pct(vals):
    v = [x for x in vals if x is not None]
    if not v:
        return None
    return 100.0 * (math.exp(sum(math.log(1 + x / 100.0) for x in v) / len(v)) - 1)


MB = float(1 << 20)
COLS = [("Per-kernel oracle", "Oracle"), ("Flush-only control", "Flush ctrl"), ("Ours", "Ours fwd"),
        ("Ours (reverse trials)", "Ours rev"), ("Ours-SW", "Ours-SW"), ("Ours-SWP", "Ours-SWP")]


def cell(rows, policy):
    if policy not in rows:
        return "-"
    v = rel(rows, policy)
    pick = rows[policy].get("k1_k2", "")
    return ("(%s) " % pick if pick else "") + ("n/a" if v is None else "%+.2f%%" % v)


def row_line(label, rows):
    bf = rows["Best fixed"]
    return "| %s | (%s) %.2f MB | %s |" % (label, bf.get("k1_k2", ""), bf["steady_dram_B"] / MB,
                                         " | ".join(cell(rows, p) for p, _ in COLS))


def write_report_tables(out, base, cw):
    head = ("| | Best fixed | " + " | ".join(n for _, n in COLS) + " |\n|---|---|" + "---|" * len(COLS))
    L = ["# Report tables (generated)", "",
         "Generated by `tools/make_figures.py` from the `summary.json` files; rerun it after new experiments.",
         "Steady-state DRAM traffic (iterations 5 to N). Percentages are relative to best fixed in the same row",
         "(negative = less traffic). Picks are (K1,K2) CTC ways; Ours-SW/SWP picks are identical in forward and",
         "reverse order unless the summary table below says otherwise.", ""]
    L += ["## Table 1. Baseline configuration, all workloads", "", head]
    for wl, name in WORKLOADS:
        if wl in base:
            L.append(row_line(name, base[wl]))
    L += ["", "PageRank uses an 8 MiB L2; the other workloads use 4 MiB. All use 16 ways and a DRAM cache of 37.5% of",
          "the footprint.", ""]
    rob = {wl: {c: load(wl, c) for c in CONFIGS[wl] if load(wl, c)} for wl, _ in WORKLOADS}
    for wl, name in WORKLOADS:
        if len(rob[wl]) > 1:
            L += ["## Robustness: %s" % name, "", head.replace("| |", "| Config |", 1)]
            for c, rows in rob[wl].items():
                L.append(row_line(c, rows))
            L.append("")
    if cw:
        L += ["## PageRank cache-way matrix (8 MiB L2, equal capacity)", "", head.replace("| |", "| Ways |", 1)]
        for w, rows in cw.items():
            L.append(row_line("%d ways" % w, rows))
        L.append("")
    # summary across robustness configurations
    allrows = [(wl, c, r) for wl in rob for c, r in rob[wl].items()]
    if allrows:
        def stats(fwd, rev=None):
            vals = [rel(r, fwd) for _, _, r in allrows if fwd in r]
            vals = [0.0 if v is None else v for v in vals]
            agree = None
            if rev:
                agree = sum(1 for _, _, r in allrows if fwd in r and rev in r
                            and r[fwd].get("k1_k2") == r[rev].get("k1_k2"))
            return (len(vals), agree, sum(v < 0 for v in vals), sum(v <= 0.5 for v in vals), max(vals))
        L += ["## Summary across all robustness configurations", "",
              "| Policy | Configs | Fwd = rev picks | Better than best fixed | Within 0.5% or better | Worst |",
              "|---|---:|---:|---:|---:|---:|"]
        for fwd, rev, name in (("Ours", "Ours (reverse trials)", "Ours (original), forward"),
                               ("Ours (reverse trials)", None, "Ours (original), reverse"),
                               ("Ours-SW", "Ours-SW (reverse)", "Ours-SW"),
                               ("Ours-SWP", "Ours-SWP (reverse)", "Ours-SWP")):
            n, agree, better, within, worst = stats(fwd, rev)
            L.append("| %s | %d | %s | %d | %d | %+.2f%% |" % (name, n, "-" if agree is None else agree,
                                                              better, within, worst))
        L.append("")
    # re-profiling runs
    if os.path.isdir(POLICYDIR):
        runs = sorted(d for d in os.listdir(POLICYDIR) if os.path.exists(os.path.join(POLICYDIR, d, "summary.json")))
        if runs:
            L += ["## Periodic re-profiling runs (`simulator/results/policy/`)", "", head.replace("| |", "| Run |", 1)]
            for d in runs:
                L.append(row_line(d, load_path(os.path.join(POLICYDIR, d, "summary.json"))))
            L.append("")
    with open(os.path.join(out, "report_tables.md"), "w") as f:
        f.write("\n".join(L) + "\n")


HEAT_COLS = [("Ours", "Ours\n(fwd)"), ("Ours (reverse trials)", "Ours\n(rev)"), ("Ours-SW", "Ours-SW"),
             ("Ours-SWP", "Ours-SWP\n(proposed)"), ("Per-kernel oracle", "Oracle"),
             ("Flush-only control", "Flush-only\ncontrol")]
HEAT_LIM = 10.0            # colour saturates at +/- this many percent; the cell text shows the true value


def all_in_one(out, cw, table):
    """One heatmap: rows = workload x configuration, columns = policies."""
    rows = []                                   # (workload label, config label, rows dict)
    for wl, name in WORKLOADS:
        for c in CONFIGS[wl]:
            r = load(wl, c)
            if r and r["Best fixed"]["steady_dram_B"] > 0:
                rows.append((name, CONFIG_LABEL.get(c, c), r))
        if wl == "pagerank":
            for w in (8, 32):
                if w in cw:
                    rows.append((name, "%d-way" % w, cw[w]))
    if not rows:
        return
    vals = [[rel(r, key) if key in r else None for key, _ in HEAT_COLS] for _, _, r in rows]
    cmap = LinearSegmentedColormap.from_list("traffic", ["#2a78d6", "#f1f0ec", "#eb6834"])
    norm = TwoSlopeNorm(vmin=-HEAT_LIM, vcenter=0.0, vmax=HEAT_LIM)
    n, m = len(rows), len(HEAT_COLS)
    fig, ax = plt.subplots(figsize=(8.6, 0.27 * n + 1.6), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for i, rv in enumerate(vals):
        for j, v in enumerate(rv):
            if v is None:
                ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor=SURFACE, edgecolor=SURFACE, linewidth=2))
                ax.text(j + 0.5, i + 0.5, "-", ha="center", va="center", fontsize=7.5, color=INK2)
                continue
            clipped = max(-HEAT_LIM, min(HEAT_LIM, v))
            ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor=cmap(norm(clipped)), edgecolor=SURFACE,
                                       linewidth=2))
            txt = ("%+.0f%%" % v) if abs(v) >= 100 else ("+0.00%" if abs(v) < 0.005 else "%+.2f%%" % v)
            dark = abs(clipped) > 0.75 * HEAT_LIM
            ax.text(j + 0.5, i + 0.5, txt, ha="center", va="center", fontsize=7.5,
                    color=SURFACE if dark else INK, fontweight="bold" if j == 3 else "normal")
            wl_name, cfg, _ = rows[i]
            table.append({"figure": "4", "workload": wl_name, "config": cfg, "policy": HEAT_COLS[j][0],
                          "value_pct": "%.2f" % v})
    ax.set_xlim(0, m)
    ax.set_ylim(n, 0)
    ax.set_xticks([j + 0.5 for j in range(m)])
    ax.set_xticklabels([lab for _, lab in HEAT_COLS], fontsize=8.5, color=INK)
    ax.xaxis.tick_top()
    ax.get_xticklabels()[3].set_fontweight("bold")
    ax.set_yticks([i + 0.5 for i in range(n)])
    ax.set_yticklabels([cfg for _, cfg, _ in rows], fontsize=8, color=INK)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    # workload group labels and separators
    start = 0
    for i in range(1, n + 1):
        if i == n or rows[i][0] != rows[start][0]:
            name = rows[start][0] + (" *" if rows[start][0] == "SpMV" else "")
            ax.text(-1.05, (start + i) / 2, name, ha="right", va="center", fontsize=9, color=INK,
                    fontweight="bold", transform=ax.transData, clip_on=False)
            if i < n:
                ax.axhline(i, color=INK2, linewidth=1.2)
            start = i
    ax.set_title("Steady-state DRAM traffic relative to best fixed, every workload and configuration\n"
                 "blue = less traffic, orange = more (colour saturates at +/-%d%%; cells show the true value)"
                 % HEAT_LIM, loc="left", fontsize=10, color=INK, pad=34, x=-0.33)
    fig.text(0.01, 0.01, "* SpMV: oracle gain is the L2 capacity-cliff artifact (reproduced by the flush-only "
             "control). '-' = not run (no flush control when the oracle equals best fixed).",
             fontsize=7.5, color=INK2)
    fig.subplots_adjust(left=0.28, right=0.99, top=1 - 1.05 / (0.27 * n + 1.6), bottom=0.45 / (0.27 * n + 1.6))
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(out, "fig_all_in_one." + ext), dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "simulator", "results", "figures"))
    ap.add_argument("--results", default=None, help="robustness results folder "
                    "(default: simulator/results/robustness)")
    a = ap.parse_args()
    global RESULTS
    if a.results:
        RESULTS = a.results
    os.makedirs(a.out, exist_ok=True)

    table = []
    base = {}
    for wl, name in WORKLOADS:
        rows = load(wl, "baseline")
        if rows is None:
            print("skipped %s: no baseline summary.json (run tools/run_robustness.py --workloads %s)" % (name, wl))
            continue
        base[wl] = rows

    # ---------------------------------------------------------------- figure 1
    present = [(wl, name) for wl, name in WORKLOADS if wl in base]
    gm_label = "GMean" + (" (no SpMV)" if any(wl in GMEAN_EXCLUDE for wl, _ in present) else "")
    groups = [name for _, name in present] + [gm_label]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.4), gridspec_kw={"height_ratios": [2.2, 1]},
                                   facecolor=SURFACE)
    series = []
    for key, label, colour in POLICIES:
        vals = [rel(base[wl], key) for wl, _ in present]
        vals.append(gmean_pct([v for (wl, _), v in zip(present, vals) if wl not in GMEAN_EXCLUDE]))
        series.append((label, colour, vals))
        for (wl, name), v in zip(present + [("gmean", gm_label)], vals):
            table.append({"figure": "1a", "workload": name, "config": "baseline", "policy": label,
                          "value_pct": "" if v is None else "%.2f" % v})
    style(ax1)
    bars(ax1, groups, series, YLIM)
    ax1.set_ylabel("DRAM traffic vs\nbest fixed (%)", color=INK, fontsize=10)
    ax1.set_title("(a) Steady-state DRAM traffic relative to the best fixed CTC allocation (lower is better)",
                  loc="left", fontsize=10.5, color=INK, pad=26)
    ax1.legend(ncol=5, fontsize=8, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0),
               labelcolor=INK, handlelength=1.2, columnspacing=1.2)
    if "spmv" in base:
        ax1.text(0.0, -0.17, "SpMV oracle: L2 capacity-cliff artifact, reproduced by the flush-only control "
                 "(not a tag-cache benefit; left out of GMean). Clipped bars show their true value.",
                 transform=ax1.transAxes, fontsize=7.5, color=INK2)

    oseries = []
    for fwd, rev, label in ORDER_PAIRS:
        vals = []
        for wl, _ in present:
            f, r = rel(base[wl], fwd), rel(base[wl], rev)
            vals.append(None if f is None or r is None else abs(f - r))
        oseries.append((label, ORDER_COLORS[label], vals))
        for (wl, name), v in zip(present, vals):
            table.append({"figure": "1b", "workload": name, "config": "baseline", "policy": label,
                          "value_pct": "" if v is None else "%.2f" % v})
    style(ax2)
    top = max([v for _, _, vs in oseries for v in vs if v is not None] + [1.0])
    bars(ax2, [name for _, name in present], oseries, (0, min(20.0, top * 1.25)))
    ax2.set_ylabel("|fwd - rev|\n(pct. points)", color=INK, fontsize=10)
    ax2.set_title("(b) Trial-order sensitivity: difference between forward and reverse candidate order (0 = none)",
                  loc="left", fontsize=10.5, color=INK)
    ax2.legend(ncol=3, fontsize=8, frameon=False, loc="upper center", labelcolor=INK)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(a.out, "fig_policy_comparison." + ext), dpi=200, facecolor=SURFACE)
    plt.close(fig)

    # ---------------------------------------------------------------- figure 2
    rob = [(wl, name) for wl, name in WORKLOADS if any(load(wl, c) for c in CONFIGS[wl])]
    if rob:
        ncols = 2 if len(rob) > 4 else 1
        nrows = math.ceil(len(rob) / ncols)
        fig, axes = plt.subplots(nrows, ncols, figsize=(9 if ncols == 1 else 12, 2.3 * nrows + 0.6),
                                 facecolor=SURFACE, squeeze=False)
        for ax in axes.flat[len(rob):]:
            ax.set_visible(False)
        keep = [p for p in POLICIES if p[0] in ("Ours", "Ours-SWP", "Per-kernel oracle")]
        for ax, (wl, name) in zip(axes.flat, rob):
            cfgs = [c for c in CONFIGS[wl] if load(wl, c)]
            data = {c: load(wl, c) for c in cfgs}
            series = []
            for key, label, colour in keep:
                vals = [rel(data[c], key) for c in cfgs]
                series.append((label, colour, vals))
                for c, v in zip(cfgs, vals):
                    table.append({"figure": "2", "workload": name, "config": c, "policy": label,
                                  "value_pct": "" if v is None else "%.2f" % v})
            style(ax)
            allv = [v for _, _, vs in series for v in vs if v is not None] + [0.0]
            lo = max(YLIM[0], min(-1.0, min(allv) * 1.25))
            hi = min(YLIM[1], max(1.0, max(allv) * 1.25))
            bars(ax, [CONFIG_LABEL.get(c, c) for c in cfgs], series, (lo, hi))
            if ncols == 2:
                ax.tick_params(axis="x", labelsize=8)
            if max(abs(v) for v in allv) < 0.25:
                ax.text(0.5, 0.75, "every policy within 0.25% of best fixed in every configuration",
                        transform=ax.transAxes, ha="center", fontsize=8.5, color=INK2)
            for i, c in enumerate(cfgs):
                if data[c]["Best fixed"]["steady_dram_B"] == 0:
                    ax.annotate("fits in L2", (i, 0), xytext=(0, 4), textcoords="offset points",
                                ha="center", fontsize=7.5, color=INK2)
            ax.set_ylabel("vs best\nfixed (%)", color=INK, fontsize=9.5)
            ax.set_title(name, loc="left", fontsize=10.5, color=INK)
        handles = [Patch(facecolor=colour, label=label) for _, label, colour in keep]
        top = 1 - 0.5 / (2.3 * nrows + 0.6)           # leave about 0.5 in for title and legend
        fig.suptitle("Steady-state DRAM traffic relative to best fixed, per robustness configuration "
                     "(each panel has its own scale; clipped bars show their true value)",
                     x=0.01, y=0.995, ha="left", va="top", fontsize=10.5, color=INK)
        fig.legend(handles=handles, ncol=3, fontsize=8.5, frameon=False, loc="upper left",
                   bbox_to_anchor=(0.005, 1 - 0.3 / (2.3 * nrows + 0.6)), labelcolor=INK)
        fig.tight_layout(rect=(0, 0, 1, top))
        for ext in ("png", "pdf"):
            fig.savefig(os.path.join(a.out, "fig_robustness." + ext), dpi=200, facecolor=SURFACE)
        plt.close(fig)

    # ---------------------------------------------------------------- figure 3 (cache-way)
    ways = [w for w in (8, 16, 32) if load_path(os.path.join(CACHEWAY, "pagerank_50_8mb_%dway" % w, "summary.json"))]
    cw = {w: load_path(os.path.join(CACHEWAY, "pagerank_50_8mb_%dway" % w, "summary.json")) for w in ways}
    if ways:
        fig, ax = plt.subplots(figsize=(7.5, 3.4), facecolor=SURFACE)
        series = []
        for key, label, colour in POLICIES:
            vals = [rel(cw[w], key) for w in ways]
            series.append((label, colour, vals))
            for w, v in zip(ways, vals):
                table.append({"figure": "3", "workload": "PageRank", "config": "%d-way" % w, "policy": label,
                              "value_pct": "" if v is None else "%.2f" % v})
        style(ax)
        allv = [v for _, _, vs in series for v in vs if v is not None] + [0.0]
        bars(ax, ["%d ways (%d sets)" % (w, 8 * 1024 * 1024 // (128 * w)) for w in ways], series,
             (max(YLIM[0], min(-1.0, min(allv) * 1.25)), min(YLIM[1], max(1.0, max(allv) * 1.25))))
        ax.set_ylabel("DRAM traffic vs\nbest fixed (%)", color=INK, fontsize=10)
        ax.set_title("PageRank, 8 MiB L2: equal capacity, different associativity", loc="left", fontsize=10.5,
                     color=INK, pad=24)
        ax.legend(ncol=3, fontsize=7.5, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), labelcolor=INK)
        fig.tight_layout()
        for ext in ("png", "pdf"):
            fig.savefig(os.path.join(a.out, "fig_cacheway." + ext), dpi=200, facecolor=SURFACE)
        plt.close(fig)
    else:
        print("skipped cache-way figure: run tools/run_pagerank_cache_matrix.sh")

    # ---------------------------------------------------------------- figure 4 (all in one)
    all_in_one(a.out, cw, table)

    write_report_tables(a.out, base, cw)

    # ---------------------------------------------------------------- table view
    with open(os.path.join(a.out, "figures_data.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["figure", "workload", "config", "policy", "value_pct"])
        w.writeheader()
        w.writerows(table)
    with open(os.path.join(a.out, "figures_data.md"), "w") as f:
        f.write("Values plotted in the figures. Figure 1a and 2: steady-state DRAM traffic relative to best fixed\n"
                "(%, negative = less traffic). Figure 1b: |forward - reverse| in percentage points.\n\n")
        f.write("| figure | workload | config | policy | value |\n|---|---|---|---|---:|\n")
        for r in table:
            f.write("| %s | %s | %s | %s | %s |\n" % (r["figure"], r["workload"], r["config"], r["policy"],
                                                      (r["value_pct"] + ("" if r["figure"] == "1b" else "%"))
                                                      if r["value_pct"] else "n/a"))
    print("wrote fig_policy_comparison, fig_robustness, fig_cacheway, fig_all_in_one (.png, .pdf), figures_data.{csv,md} "
          "and report_tables.md in %s" % a.out)


if __name__ == "__main__":
    main()
