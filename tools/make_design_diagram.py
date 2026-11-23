#!/usr/bin/env python3
"""Draw the set-dueling design diagram (future work) for the report.

Writes docs/figures/set_dueling_design.{png,pdf,svg}. No simulator data is used.
  env -u LD_LIBRARY_PATH python3 tools/make_design_diagram.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "docs", "figures")

SURFACE, INK, INK2, LINE = "#fcfcfb", "#0b0b0b", "#52514e", "#c3c2b7"
LEADER, FOLLOWER, ACCENT = "#2a78d6", "#e4e3df", "#eb6834"
PAIRS = [(a, b) for a in (0, 1, 2, 4) for b in (0, 1, 2, 4)]


def box(ax, x, y, w, h, text, fc=SURFACE, ec=LINE, size=9, weight="normal", color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.012",
                                fc=fc, ec=ec, lw=1.0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=color, weight=weight)


def arrow(ax, x0, y0, x1, y1, text=None, dy=0.018, color=INK2):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=11, lw=1.2, color=color))
    if text:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 + dy, text, ha="center", va="bottom", fontsize=7.8, color=INK2)


def main():
    os.makedirs(OUT, exist_ok=True)
    fig = plt.figure(figsize=(11, 6.2), facecolor=SURFACE)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.02, 0.965, "Set-dueling selection of per-kernel CTC sizes (proposed future work)",
            fontsize=12.5, color=INK, weight="bold", va="top")
    ax.text(0.02, 0.925, "A few leader sets permanently run each (K1,K2) pair; all other sets follow the pair whose "
            "leaders produced the least DRAM traffic.", fontsize=9, color=INK2, va="top")

    # ---- L2 sets column
    x0, y0, w, h = 0.04, 0.24, 0.12, 0.61
    ax.text(x0 + w / 2, y0 + h + 0.02, "L2 sets (8 MiB, 16-way: 4,096)", ha="center", fontsize=9.5, color=INK, weight="bold")
    n = 64
    for i in range(n):
        leader = i % 4 == 1
        ax.add_patch(Rectangle((x0, y0 + h - (i + 1) * h / n), w, h / n * 0.88,
                               fc=LEADER if leader else FOLLOWER, ec="none"))
    ax.text(x0 + w + 0.015, y0 + 0.02, "16 groups x 8 leader sets = 128\n(3% of sets, spread by set index)",
            ha="left", va="bottom", fontsize=7.8, color=INK2)
    ax.add_patch(Rectangle((0.19, 0.80), 0.018, 0.022, fc=LEADER, ec="none"))
    ax.text(0.213, 0.811, "leader set (fixed pair)", fontsize=8, va="center", color=INK)
    ax.add_patch(Rectangle((0.19, 0.765), 0.018, 0.022, fc=FOLLOWER, ec="none"))
    ax.text(0.213, 0.776, "follower set (current winner)", fontsize=8, va="center", color=INK)

    # ---- per-group counters
    cx, cy, cw, ch = 0.40, 0.24, 0.20, 0.61
    ax.text(cx + cw / 2, cy + ch + 0.02, "Traffic counter per pair", ha="center", fontsize=9.5,
            color=INK, weight="bold")
    rows = 8
    for idx, (a, b) in enumerate(PAIRS):
        col, row = divmod(idx, rows)
        bx = cx + col * (cw / 2) + 0.012
        by = cy + ch - (row + 1) * (ch / rows) + 0.012
        box(ax, bx, by, cw / 2 - 0.03, ch / rows - 0.028, "C(%d,%d)" % (a, b), size=8.5,
            fc="#eef4fc" if (a, b) != (0, 1) else "#fdece4", ec=LEADER if (a, b) != (0, 1) else ACCENT)
    arrow(ax, x0 + w + 0.01, y0 + h * 0.62, cx - 0.01, cy + ch * 0.62,
          "DRAM bytes caused by\naccesses to leader sets\n(data, tag probes,\ntag updates, switches)", dy=0.03)

    # ---- selector
    sx, sy, sw, sh = 0.68, 0.53, 0.14, 0.16
    box(ax, sx, sy, sw, sh, "Every epoch:\nwinner = argmin C\nswitch only if saving\n> switch cost", size=8.5)
    arrow(ax, cx + cw + 0.01, cy + ch * 0.6, sx - 0.005, sy + sh / 2)

    # ---- follower register
    fx, fy, fw, fh = 0.68, 0.27, 0.14, 0.12
    box(ax, fx, fy, fw, fh, "Follower pair\n(k1, k2) = (0,1)", size=9, ec=ACCENT, weight="bold")
    arrow(ax, sx + sw / 2, sy - 0.005, fx + fw / 2, fy + fh + 0.005)

    # ---- kernel boundary
    kx, ky, kw, kh = 0.86, 0.27, 0.12, 0.12
    box(ax, kx, ky, kw, kh, "Kernel launch:\nK1 -> use k1\nK2 -> use k2", size=8.3)
    arrow(ax, kx, ky + kh / 2, fx + fw + 0.005, fy + fh / 2)

    # ---- back to follower sets
    # route under the counters: follower register -> down -> left -> up into the L2 column
    ax.plot([fx + fw / 2, fx + fw / 2, x0 + w / 2], [fy, 0.15, 0.15], color=ACCENT, lw=1.2)
    ax.add_patch(FancyArrowPatch((x0 + w / 2, 0.15), (x0 + w / 2, y0 - 0.005), arrowstyle="-|>",
                                 mutation_scale=11, lw=1.2, color=ACCENT))
    ax.text(0.30, 0.125, "followers apply the winning pair at each kernel launch; leaders keep their fixed pair",
            ha="center", va="top", fontsize=7.8, color=INK2)

    # ---- hardware cost note
    ax.text(0.62, 0.125, "Hardware cost: 16 counters, a comparator, one (k1,k2) register;\n"
            "group id is a function of the set index (no per-set storage).",
            fontsize=7.8, color=INK2, va="top")

    for ext in ("png", "pdf", "svg"):
        fig.savefig(os.path.join(OUT, "set_dueling_design." + ext), dpi=200, facecolor=SURFACE)
    print("wrote docs/figures/set_dueling_design.{png,pdf,svg}")


if __name__ == "__main__":
    main()
