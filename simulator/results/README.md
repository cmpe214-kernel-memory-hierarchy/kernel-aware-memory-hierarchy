# Simulator results: what is current

Use only the **current** folders for the final report. They were produced by the current simulator (accounting checks,
steady-window selection of best fixed and oracle, flush-only control, original `Ours`, `Ours-SW` and `Ours-SWP` in
forward and reverse order). `tools/run_all_experiments.sh` regenerates all of them.

## Current

| Folder | Content | Produced by |
|---|---|---|
| `robustness/<workload>/<config>/` | PageRank, SpMV, Jacobi, BFS in every robustness configuration (baseline, DRAM cache 25%/50%, write-fetch, L2 sizes) | `tools/run_robustness.py` |
| `robustness/robustness_*.md` | one-line-per-configuration summaries of the above | `tools/run_robustness.py` |
| `robustness/spmv_size/rows_*/` | SpMV input-size sweep (capacity cliff) | `tools/run_all_experiments.sh` step 6 |
| `cacheway/pagerank_50_8mb_{8,16,32}way/` | PageRank cache-way matrix, 8 MiB L2 | `tools/run_pagerank_cache_matrix.sh` |
| `policy/` | periodic re-profiling runs (BFS at 2/4/8 MiB L2, PageRank at 16 MiB L2) | `tools/run_all_experiments.sh` step 7 |
| `figures/` | report figures, `figures_data.md` and `report_tables.md` (all report tables) | `tools/make_figures.py` |

The baseline configuration of each workload is `robustness/<workload>/baseline/`.

## Historical (kept for reference, do not quote in the report)

These were produced before the November 21-22, 2026 changes. Best-fixed and fixed-size traffic is unchanged by those
changes, but the adaptive policy columns, the oracle selection window and the absence of SW/SWP/control rows make
them inconsistent with the current results.

| Folder | What it was | Superseded by |
|---|---|---|
| `pagerank_50_8mb_{8,16,32}way/` and `.log` | cache-way matrix with the original policy | `cacheway/` |
| `bfs_33_default_reverse/`, `bfs_33_adapt4_reverse/`, `bfs_33_adapt8_reverse/` | BFS with the original policy | `robustness/bfs/`, `policy/` |
| `jacobi/`, `spmv/` | first Jacobi and SpMV runs | `robustness/jacobi/`, `robustness/spmv/` |
| repository-level `results/` | early static and dynamic test workloads (zip archives, PDF summary) | `docs/SIMULATOR_VALIDATION.md` sections 1-3 |
