#!/usr/bin/env python3
"""Compare against the base paper's setting: a fixed 4-way CTC (4 of 16 L2 ways) for the whole run.

Reads the committed results (no simulation) and reports, for every workload and configuration,
the steady-state DRAM traffic of best fixed, Ours-SWP and the per-kernel oracle relative to
Fixed-4, the CTC size the paper's evaluation uses (Hong et al., HPCA 2024). Negative means
less traffic than the paper's setting.

Writes simulator/results/figures/vs_paper_fixed4.{csv,md} and fig_vs_paper.{png,pdf}: a stacked bar
per workload splitting the saving into "choosing the right fixed size" (best fixed vs Fixed-4) and the
extra from per-kernel switching (Ours-SWP vs best fixed). SpMV is left out (capacity-cliff artifact);
GNN uses its re-profiling run (policy/gnn_adapt12) because one early decision misses its phases.

Usage (from the repository root):
  env -u LD_LIBRARY_PATH python3 tools/compare_vs_paper.py
"""
import csv
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_figures as mf  # noqa: E402  (WORKLOADS, CONFIGS, CONFIG_LABEL, results layout)

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RESULTS = os.path.join(ROOT, "simulator", "results")
OUT = os.path.join(RESULTS, "figures")
PAPER = "Fixed-4"
COLS = [("Best fixed", "best_fixed"), ("Ours-SWP", "ours_swp"), ("Per-kernel oracle", "oracle")]


def rows_of(path):
    try:
        with open(path) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    return {r["policy"]: r for r in d["rows"]}


def vs_paper(rows, policy):
    base = rows[PAPER]["steady_dram_B"]
    if policy not in rows or base <= 0:
        return None
    return 100.0 * (rows[policy]["steady_dram_B"] - base) / base


def collect():
    out = []
    for wl, name in mf.WORKLOADS:
        for cfg in mf.CONFIGS.get(wl, []):
            r = rows_of(os.path.join(RESULTS, "robustness", wl, cfg, "summary.json"))
            if r and PAPER in r and r[PAPER]["steady_dram_B"] > 0:
                out.append(("robustness", name, mf.CONFIG_LABEL.get(cfg, cfg), r))
        if wl == "pagerank":
            for ways in (8, 32):
                r = rows_of(os.path.join(RESULTS, "cacheway", "pagerank_50_8mb_%dway" % ways, "summary.json"))
                if r and PAPER in r:
                    out.append(("cache-way", name, "%d-way L2" % ways, r))
    for path in sorted(glob.glob(os.path.join(RESULTS, "policy", "*", "summary.json"))):
        r = rows_of(path)
        if r and PAPER in r and r[PAPER]["steady_dram_B"] > 0:
            out.append(("re-profiling", os.path.basename(os.path.dirname(path)), "", r))
    return out


FIG_ORDER = [("pagerank", "PageRank", None), ("gnn", "GNN (re-profiling)", "gnn_adapt12"),
             ("coloring", "Graph coloring", None), ("cc", "Conn. components", None), ("atax", "ATAX", None),
             ("cf", "Collab. filtering", None), ("bfs", "BFS", None), ("jacobi", "Jacobi", None)]


def figure():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    rows = []
    for wl, name, policy_run in FIG_ORDER:
        base = rows_of(os.path.join(RESULTS, "robustness", wl, "baseline", "summary.json"))
        swp_src = rows_of(os.path.join(RESULTS, "policy", policy_run, "summary.json")) if policy_run else base
        if not base or not swp_src or PAPER not in base:
            continue
        bf, swp = vs_paper(base, "Best fixed"), vs_paper(swp_src, "Ours-SWP")
        if bf is None or swp is None:
            continue
        rows.append((name, -bf, -swp))                     # savings, in percent (positive = less traffic)
    if not rows:
        return
    rows.sort(key=lambda r: r[2])
    GRAY, BLUE, INK, INK2, LIM = "#9AA0A8", "#2A78D6", "#1F232B", "#5B626E", 30.0
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=200)
    for yi, (name, bf, swp) in enumerate(rows):
        size = max(0.0, min(bf, swp))                      # saving a fixed size already reaches
        extra = max(0.0, swp - bf)                          # extra from per-kernel switching
        s_c = min(size, LIM)
        e_c = min(extra, LIM - s_c)
        ax.barh(yi, s_c, color=GRAY, height=0.62, edgecolor="white", linewidth=2)
        ax.barh(yi, e_c, left=s_c, color=BLUE, height=0.62, edgecolor="white", linewidth=2)
        if size + extra > LIM:                             # axis break marker
            ax.text(LIM - 0.6, yi, "//", va="center", ha="center", fontsize=13, color="white", fontweight="bold")
        label = "%.1f%%" % swp if abs(swp) >= 0.05 else "0.0%  (picks the paper's 4 ways)"
        ax.text(min(size + extra, LIM) + 0.4, yi, label, va="center", fontsize=11, color=INK)
        if e_c >= 0.8:
            ax.text(s_c + e_c / 2, yi, "+%.1f" % extra, va="center", ha="center", fontsize=9.5, color="white",
                    fontweight="bold")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=11, color=INK)
    ax.set_xlim(0, LIM + 9)
    ticks = list(range(0, int(LIM) + 1, 5))
    ax.set_xticks(ticks)
    ax.set_xticklabels(["%d%%" % t for t in ticks], color=INK2)
    ax.set_xlabel("DRAM traffic saved vs the paper's fixed 4-way CTC (baseline configuration; axis cut at 30%)",
                  color=INK2)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#D5D8DE")
    ax.tick_params(length=0)
    ax.grid(axis="x", color="#ECEEF1")
    ax.set_axisbelow(True)
    ax.legend(handles=[Patch(color=GRAY, label="choosing the right fixed size"),
                       Patch(color=BLUE, label="extra from per-kernel switching (Ours-SWP)")],
              loc="upper center", bbox_to_anchor=(0.45, 1.09), ncol=2, frameon=False, fontsize=10.5)
    ax.set_title("Where the savings over the paper's setting come from", loc="left", fontsize=14, color=INK,
                 pad=30)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, "fig_vs_paper." + ext))
    plt.close(fig)


def main():
    data = collect()
    if not data:
        sys.exit("no results found under simulator/results/")
    os.makedirs(OUT, exist_ok=True)
    table = []
    for group, name, cfg, r in data:
        rec = {"group": group, "workload": name, "config": cfg,
               "paper_fixed4_MB": "%.2f" % (r[PAPER]["steady_dram_B"] / 1e6)}
        for pol, key in COLS:
            v = vs_paper(r, pol)
            rec[key + "_vs_paper_pct"] = "" if v is None else "%.2f" % v
            rec[key + "_pick"] = r[pol]["k1_k2"] if pol in r else ""
        table.append(rec)
    with open(os.path.join(OUT, "vs_paper_fixed4.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    fmt = lambda v: "-" if v == "" else ("%+.2f%%" % float(v))
    lines = ["Steady-state DRAM traffic relative to the base paper's setting, a fixed 4-way CTC (Fixed-4).",
             "Negative = less traffic than the paper's setting. Generated by tools/compare_vs_paper.py.", "",
             "| Group | Workload | Config | Paper Fixed-4 (MB) | Best fixed | Ours-SWP | Oracle |",
             "|---|---|---|---:|---:|---:|---:|"]
    for t in table:
        lines.append("| %s | %s | %s | %s | (%s) %s | (%s) %s | (%s) %s |" % (
            t["group"], t["workload"], t["config"], t["paper_fixed4_MB"],
            t["best_fixed_pick"], fmt(t["best_fixed_vs_paper_pct"]),
            t["ours_swp_pick"], fmt(t["ours_swp_vs_paper_pct"]),
            t["oracle_pick"], fmt(t["oracle_vs_paper_pct"])))
    with open(os.path.join(OUT, "vs_paper_fixed4.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    figure()
    print("\nwrote %s/vs_paper_fixed4.{csv,md} and fig_vs_paper.{png,pdf}" % os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
