#!/usr/bin/env python3
"""Robustness sweep: do the conclusions survive changes to the model's assumptions?

For each workload, the simulator is re-run with one assumption changed at a time
(DRAM-cache size, write-miss policy, L2 capacity). The question is not whether
the absolute traffic moves (it should) but whether the *ranking* holds:
which fixed size is best, where Ours lands relative to best fixed and the
oracle, whether forward/reverse picks agree, and whether the flush-only control
explains the oracle's gain.

Usage (from the repository root):
  env -u LD_LIBRARY_PATH python3 tools/run_robustness.py --workloads spmv jacobi bfs
  env -u LD_LIBRARY_PATH python3 tools/run_robustness.py --workloads pagerank --jobs 2

Each run's normal output lands in simulator/results/robustness/<workload>/<config>/.
The combined table is written to simulator/results/robustness/robustness_<workloads>.{csv,md}.
Runs whose summary.json already exists are reused unless --force is given.
"""
import argparse
import csv
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SIM = os.path.join(ROOT, "simulator", "ctcsim.py")

WORKLOADS = {
    # name: (trace, iterations, extra simulator options)
    "spmv": ("workloads/spmv/spmv_32768.npz", 12, []),
    "jacobi": ("workloads/jacobi/jacobi_768.npz", 12, []),
    "bfs": ("workloads/bfs/bfs_web_google.npz", 33, []),
    "pagerank": ("workloads/pagerank/pagerank.npz", 50, ["--l2-mb", "8"]),
    # Shweta's traces (3 phases A/B/C, and 4 phases of 12 iterations)
    "coloring": ("workloads/coloring/coloring.npz", 300, []),
    "gnn": ("workloads/gnn/gnn_cuda.npz", 48, []),
    # PolyBench ATAX model trace (static; workloads/atax/gen_atax_trace.py)
    "atax": ("workloads/atax/atax_2080.npz", 20, []),
    # connected components on R-MAT scale 21 (static; workloads/cc/gen_cc_trace.py)
    "cc": ("workloads/cc/cc_rmat21.npz", 12, []),
    # collaborative filtering, ALS-style (static; workloads/cf/gen_cf_trace.py)
    "cf": ("workloads/cf/cf.npz", 12, []),
}

CONFIGS = [
    # name, options, workloads it applies to (None = all)
    ("baseline", [], None),
    ("dc-25%", ["--dc-ratio", "0.25"], None),
    ("dc-50%", ["--dc-ratio", "0.5"], None),
    ("write-fetch", ["--write-fetch"], None),
    ("L2-2MiB", ["--l2-mb", "2"], ["spmv", "jacobi", "bfs", "coloring", "gnn", "atax", "cc", "cf"]),
    ("L2-4.5MiB", ["--l2-mb", "4.5"], ["spmv"]),
    ("L2-8MiB", ["--l2-mb", "8"], ["bfs", "coloring", "gnn", "atax", "cc", "cf"]),
    ("L2-4MiB", ["--l2-mb", "4"], ["pagerank"]),
    ("L2-16MiB", ["--l2-mb", "16"], ["pagerank"]),
]

MB = 1 << 20


def run(workload, cfg, opts, jobs, force):
    trace, iters, extra = WORKLOADS[workload]
    out = os.path.join(ROOT, "simulator", "results", "robustness", workload, cfg)
    summary = os.path.join(out, "summary.json")
    if os.path.exists(summary) and not force:
        return summary
    os.makedirs(out, exist_ok=True)
    # later options override earlier ones (argparse keeps the last value)
    cmd = [sys.executable, SIM, "--trace", os.path.join(ROOT, trace), "--iters", str(iters),
           "--jobs", str(jobs), "--reverse-check", "--out", out] + extra + opts
    env = dict(os.environ)
    env.pop("LD_LIBRARY_PATH", None)
    env.setdefault("MPLCONFIGDIR", "/tmp/ctcsim-matplotlib")
    print("running %-9s %-12s ..." % (workload, cfg), flush=True)
    with open(os.path.join(out, "run.log"), "w") as log:
        log.write("$ " + " ".join(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    return summary


def summarize(workload, cfg, path):
    with open(path) as f:
        s = json.load(f)
    rows = {r["policy"]: r for r in s["rows"]}
    w = "steady"
    bf = rows["Best fixed"]["%s_dram_B" % w]
    pct = lambda name: ("" if name not in rows else "n/a (0 MB)" if not bf else
                        "%+.2f%%" % (100.0 * (rows[name]["%s_dram_B" % w] - bf) / bf))
    fixed = {k: rows["Fixed-%d" % k]["%s_dram_B" % w] for k in (0, 1, 2, 4)}
    fixed_rank = "<".join(str(k) for k in sorted(fixed, key=fixed.get))
    fwd = rows["Ours"]["k1_k2"]
    rev = rows.get("Ours (reverse trials)", {}).get("k1_k2", "")
    return {
        "workload": workload, "config": cfg,
        "fixed_rank_best_to_worst": fixed_rank,
        "best_fixed": rows["Best fixed"]["k1_k2"],
        "best_fixed_MB": "%.2f" % (bf / MB),
        "ours_pick": fwd, "ours_vs_bf": pct("Ours"),
        "rev_pick": rev, "rev_vs_bf": pct("Ours (reverse trials)"),
        "fwd_rev_same": "yes" if fwd == rev else "NO",
        "sw_pick": rows.get("Ours-SW", {}).get("k1_k2", ""), "sw_vs_bf": pct("Ours-SW"),
        "sw_fwd_rev_same": ("" if "Ours-SW" not in rows else
                            "yes" if rows["Ours-SW"]["k1_k2"] == rows.get("Ours-SW (reverse)", {}).get("k1_k2")
                            else "NO"),
        "swp_pick": rows.get("Ours-SWP", {}).get("k1_k2", ""), "swp_vs_bf": pct("Ours-SWP"),
        "swp_fwd_rev_same": ("" if "Ours-SWP" not in rows else
                             "yes" if rows["Ours-SWP"]["k1_k2"] == rows.get("Ours-SWP (reverse)", {}).get("k1_k2")
                             else "NO"),
        "oracle": rows["Per-kernel oracle"]["k1_k2"], "oracle_vs_bf": pct("Per-kernel oracle"),
        "flush_control_vs_bf": pct("Flush-only control"),
        "end_flush_MB": "%.2f" % (rows["Ours"]["end_flush_dram_B"] / MB),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workloads", nargs="+", default=["spmv", "jacobi", "bfs"], choices=sorted(WORKLOADS))
    ap.add_argument("--configs", nargs="+", default=None, help="subset of config names")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--force", action="store_true", help="re-run even if results exist")
    a = ap.parse_args()

    table = []
    for wl in a.workloads:
        for cfg, opts, only in CONFIGS:
            if only is not None and wl not in only:
                continue
            if a.configs and cfg not in a.configs:
                continue
            table.append(summarize(wl, cfg, run(wl, cfg, opts, a.jobs, a.force)))

    base = os.path.join(ROOT, "simulator", "results", "robustness", "robustness_" + "_".join(a.workloads))
    with open(base + ".csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(table[0].keys()))
        wr.writeheader()
        wr.writerows(table)
    cols = list(table[0].keys())
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in table]
    with open(base + ".md", "w") as f:
        f.write("Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.\n"
                "fixed_rank lists the fixed CTC sizes from least to most traffic.\n\n")
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("\nwrote %s.csv and %s.md" % (base, base))


if __name__ == "__main__":
    main()
