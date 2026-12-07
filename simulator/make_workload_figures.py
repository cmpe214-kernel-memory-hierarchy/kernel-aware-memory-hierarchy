#!/usr/bin/env python3
"""Two bar charts with all 10 workloads, from the committed summary.json files (no simulation).

For each workload it uses the real-GPU (NVBit) result when one exists, otherwise the model-trace
baseline. It prints which result folder each bar comes from.

Writes, to simulator/results/figures/:
  fig_all_vs_best_fixed.{png,pdf}  Ours-SWP vs the best single size (below 0 = less traffic)
  fig_all_vs_paper.{png,pdf}       traffic saved vs the paper's Fixed-4 (same style as the vs-paper slide)
  all_workloads.md                 the numbers and source folder behind every bar
  fig_spmv_control.{png,pdf}       SpMV: oracle vs flush-only control (why its bar is hatched)
All numbers are steady-state DRAM traffic.

Usage (from the simulator folder):
  cd simulator
  env -u LD_LIBRARY_PATH python3 make_workload_figures.py
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))  # the simulator folder
RESULTS = os.path.join(HERE, "results")
OUT = os.path.join(RESULTS, "figures")
NEED = ("Fixed-4", "Best fixed", "Per-kernel oracle", "Ours-SWP")

# (label, [candidate result folders, first match wins]); globs allowed. "nvbit" in the folder = real-GPU trace.
WORKLOADS = [
    ("PageRank", ["robustness/pagerank/baseline"]),
    ("GNN", ["policy/gnn_adapt12", "robustness/gnn/baseline"]),
    ("Graph coloring", ["robustness/coloring/baseline"]),
    ("Conn. components", ["robustness/cc/baseline"]),
    ("Collab. filtering", ["robustness/cf/baseline"]),
    # The original SpMV/Jacobi NVBit results (results/spmv, results/jacobi) predate Ours-SWP; *_nvbit are the
    # recaptured traces (Colab T4, NVBit 1.7.6). Without them these two fall back to the model-trace baseline.
    ("SpMV", ["spmv_nvbit", "robustness/spmv/baseline"]),
    ("Jacobi", ["jacobi_nvbit", "robustness/jacobi/baseline"]),
    ("ATAX", ["atax_nvbit", "robustness/atax/baseline"]),
    ("BFS", ["bfs_nvbit_adapt8", "policy/bfs_33_adapt8_l2_4mb", "robustness/bfs/baseline"]),
    ("SSSP", ["sssp_nvbit_l2_4mb"]),
]

INK, INK2, GRID = "#1F2328", "#5B6470", "#D9DDE3"
BLUE, GREEN, ORANGE, ORANGE_SOFT, GRAY = "#2A78D6", "#2E9E6B", "#EB6834", "#F8D3C4", "#9AA1AA"
LIM = 40.0  # vs-paper axis is cut here; longer bars get a "//" mark
LIM_BEST = 8.0  # vs-best-fixed axis is cut at +/- this
# SpMV's gain is the L2 capacity-cliff artifact (the flush-only control gets the same gain): drawn hatched.
ARTIFACT = {"SpMV"}
HATCH = dict(facecolor="white", edgecolor=GRAY, hatch="////", linewidth=0.8)


def load(folder):
    try:
        with open(os.path.join(RESULTS, folder, "summary.json")) as f:
            rows = {r["policy"]: r for r in json.load(f)["rows"]}
    except (OSError, ValueError, KeyError):
        return None
    return rows if all(p in rows for p in NEED) else None


def candidates(pattern):
    if any(c in pattern for c in "*?["):
        found = sorted(os.path.relpath(os.path.dirname(p), RESULTS)
                       for p in glob.glob(os.path.join(RESULTS, pattern, "summary.json")))
        return [f for f in found if "control" not in f]  # the flush-only control runs are not results
    return [pattern]


def pct(a, b):
    return 100.0 * (a - b) / b


def collect():
    data = []
    for label, patterns in WORKLOADS:
        hit = None
        for pat in patterns:
            for folder in candidates(pat):
                rows = load(folder)
                if rows:
                    hit = (folder, rows)
                    break
            if hit:
                break
        if not hit:
            print("skipped %-18s no summary.json with Ours-SWP in: %s" % (label, ", ".join(patterns)))
            continue
        folder, r = hit
        mb = {p: r[p]["steady_dram_B"] / 2**20 for p in NEED}
        gpu = "nvbit" in folder
        print("%-18s %-11s %s" % (label, "real GPU" if gpu else "model", folder))
        data.append({
            "label": label + (" *" if gpu else "") + (" (cache-size effect)" if label in ARTIFACT else ""),
            "artifact": label in ARTIFACT, "folder": folder, "gpu": gpu, "mb": mb,
            "picks": {p: r[p]["k1_k2"] for p in NEED},
            "swp_vs_best": pct(mb["Ours-SWP"], mb["Best fixed"]),
            "best_save": -pct(mb["Best fixed"], mb["Fixed-4"]),
            "swp_save": -pct(mb["Ours-SWP"], mb["Fixed-4"]),
        })
    return data


def style(ax):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0, colors=INK2)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID, linewidth=0.8)


def save(fig, name):
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, name + "." + ext), dpi=200)


def fig_vs_best(data, plt):
    rows = sorted(data, key=lambda d: -d["swp_vs_best"])  # best (most negative) at the top
    fig, ax = plt.subplots(figsize=(9, 0.48 * len(rows) + 1.7))
    style(ax)
    vals = [d["swp_vs_best"] for d in rows]
    for y, (d, v) in enumerate(zip(rows, vals)):
        vc = max(-LIM_BEST, min(LIM_BEST, v))
        kw = HATCH if d["artifact"] else dict(color=GREEN if v <= -0.5 else (ORANGE if v >= 0.5 else GRAY))
        ax.barh(y, vc, height=0.6, **kw)
        if vc != v:
            ax.text(vc + (0.4 if v < 0 else -0.4), y, "//", va="center", ha="center", fontsize=11, color=INK2,
                    fontweight="bold")
        ax.text(vc + (0.12 if v >= 0 else -0.12), y, "%+.2f%%" % (0.0 if abs(v) < 0.005 else v),
                va="center", ha="left" if v >= 0 else "right", fontsize=9.5, color=INK)
    ax.axvline(0, color=INK2, linewidth=0.8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([d["label"] for d in rows], fontsize=10.5, color=INK)
    lo = max(min(vals + [0.0]), -LIM_BEST)
    hi = min(max(vals + [0.0]), LIM_BEST)
    ax.set_xlim(lo - 2.2, hi + 1.6)
    ax.xaxis.set_major_formatter(lambda v, _: "%g%%" % v)
    ax.set_title("Our policy vs the best single size (below 0 = less traffic)", loc="left", fontsize=12.5, color=INK)
    if any(d["gpu"] for d in rows):
        ax.set_xlabel("* real-GPU (NVBit) trace; the rest are model traces.\nHatched: SpMV's gain is an L2 "
                      "cache-size effect (the flush-only control gets it too).  Axis cut at %g%%." % LIM_BEST,
                      fontsize=9, color=INK2, loc="left")
    save(fig, "fig_all_vs_best_fixed")
    plt.close(fig)


def fig_vs_paper(data, plt):
    from matplotlib.patches import Patch
    rows = sorted(data, key=lambda d: d["swp_save"])  # largest saving at the top
    fig, ax = plt.subplots(figsize=(9.5, 0.5 * len(rows) + 1.9))
    style(ax)
    for y, d in enumerate(rows):
        best, swp = max(d["best_save"], 0.0), max(d["swp_save"], 0.0)
        segs = [(0.0, min(best, swp), dict(color=GRAY))]
        if d["artifact"]:
            segs = [(0.0, swp, HATCH)]
        if d["artifact"]:
            pass
        elif swp > best:
            segs.append((best, swp, dict(color=BLUE)))
        elif best > swp:
            segs.append((swp, best, dict(facecolor=ORANGE_SOFT, edgecolor=ORANGE, linewidth=0.8)))
        for a, b, kw in segs:
            a, b = min(a, LIM), min(b, LIM)
            if b > a:
                ax.barh(y, b - a, left=a, height=0.6, **kw)
        end = min(max(best, swp), LIM)
        if max(best, swp) > LIM:
            ax.text(LIM - 0.8, y, "//", va="center", ha="center", fontsize=12,
                    color=INK2 if d["artifact"] else "white", fontweight="bold")
        s = d["swp_save"]
        ax.text(end + 0.5, y, "%.1f%%" % (0.0 if abs(s) < 0.05 else s), va="center", fontsize=10, color=INK)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([d["label"] for d in rows], fontsize=10.5, color=INK)
    top = min(max(max(d["best_save"], d["swp_save"]) for d in rows), LIM)
    ax.set_xlim(0, top * 1.15 + 2)
    ax.xaxis.set_major_formatter(lambda v, _: "%d%%" % v)
    handles = [Patch(color=GRAY, label="picking the right single size"),
               Patch(color=BLUE, label="extra from a split per kernel (ours)")]
    if any(d["best_save"] > d["swp_save"] + 1e-9 for d in rows):
        handles.append(Patch(facecolor=ORANGE_SOFT, edgecolor=ORANGE, label="missed vs the best single size"))
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=9.5)
    ax.set_title("Traffic saved vs the paper's 4 ways (longer = better)", loc="left", fontsize=12.5, color=INK)
    note = "Label = Ours-SWP saving."
    if any(d["gpu"] for d in rows):
        note += "  * real-GPU (NVBit) trace; the rest are model traces."
    if any(d["artifact"] for d in rows):
        note += "\nHatched: L2 cache-size effect, not a tag-cache gain."
    if any(max(d["best_save"], d["swp_save"]) > LIM for d in rows):
        note += "  Axis cut at %d%%." % LIM
    ax.set_xlabel(note, fontsize=9, color=INK2, loc="left")
    save(fig, "fig_all_vs_paper")
    plt.close(fig)


def fig_control(plt):
    """SpMV only: if flush-only (no tag-cache ways) saves as much as the oracle, the gain is a cache-size effect."""
    folder = next((f for f in ("spmv_nvbit", "robustness/spmv/baseline") if load(f)), None)
    if folder is None:
        return
    with open(os.path.join(RESULTS, folder, "summary.json")) as f:
        rows = {r["policy"]: r for r in json.load(f)["rows"]}
    if "Flush-only control" not in rows:
        return
    base = rows["Best fixed"]["steady_dram_B"]
    bars = [("Paper (Fixed-4)", "Fixed-4", GRAY), ("Ours-SWP", "Ours-SWP", BLUE),
            ("Per-kernel oracle", "Per-kernel oracle", BLUE), ("Flush-only control\n(no tag-cache ways)",
                                                              "Flush-only control", ORANGE)]
    vals = [pct(rows[p]["steady_dram_B"], base) for _, p, _ in bars]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    style(ax)
    for y, ((name, _, c), v) in enumerate(zip(bars, vals)):
        ax.barh(y, v, height=0.6, color=c)
        ax.text(v + (0.6 if v >= 0 else -0.6), y, "%+.1f%%" % v, va="center", ha="left" if v >= 0 else "right",
                fontsize=10, color=INK)
    ax.axvline(0, color=INK2, linewidth=0.8)
    ax.set_yticks(range(len(bars)))
    ax.set_yticklabels([b[0] for b in bars], fontsize=10, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(min(vals) - 7, max(vals) + 7)
    ax.xaxis.set_major_formatter(lambda v, _: "%g%%" % v)
    ax.set_title("SpMV: flushing alone saves more than the tag cache (a cache-size effect)",
                 loc="left", fontsize=11.5, color=INK)
    ax.set_xlabel("DRAM traffic vs best fixed (%%), steady state, %s trace" %
                  ("real-GPU" if "nvbit" in folder else "model"), fontsize=9, color=INK2, loc="left")
    save(fig, "fig_spmv_control")
    plt.close(fig)


def table(data):
    lines = ["All 10 workloads: steady-state DRAM traffic. Generated by simulator/make_workload_figures.py.", "",
             "| Workload | Trace | Result folder | Paper Fixed-4 (MiB) | Best fixed (MiB) | Oracle (MiB) | "
             "Ours-SWP (MiB) | Ours-SWP vs best fixed | Ours-SWP vs paper |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for d in data:
        mb, p = d["mb"], d["picks"]
        lines.append("| %s | %s | `%s` | %.2f | (%s) %.2f | (%s) %.2f | (%s) %.2f | %+.2f%% | %+.2f%% |" % (
            d["label"].rstrip(" *"), "real GPU" if d["gpu"] else "model", d["folder"], mb["Fixed-4"],
            p["Best fixed"], mb["Best fixed"], p["Per-kernel oracle"], mb["Per-kernel oracle"],
            p["Ours-SWP"], mb["Ours-SWP"], d["swp_vs_best"], -d["swp_save"]))
    with open(os.path.join(OUT, "all_workloads.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


def main():
    data = collect()
    if not data:
        sys.exit("no results found under simulator/results/")
    os.makedirs(OUT, exist_ok=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    table(data)
    fig_vs_best(data, plt)
    fig_vs_paper(data, plt)
    fig_control(plt)
    print("\nwrote results/figures/fig_all_vs_best_fixed.{png,pdf}, fig_all_vs_paper.{png,pdf} "
          "fig_spmv_control.{png,pdf} and all_workloads.md (%d of %d workloads)" % (len(data), len(WORKLOADS)))


if __name__ == "__main__":
    main()
