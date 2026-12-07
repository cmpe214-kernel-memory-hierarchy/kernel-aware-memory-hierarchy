# Real-GPU (NVBit) results

Five workloads have real-GPU traces captured with NVBit: SpMV, Jacobi, ATAX, BFS and SSSP. SpMV and Jacobi
were first captured by Shri (RTX 5090) before Ours-SWP existed; this branch recaptures them on Colab (Tesla T4)
with the same programs and inputs, so all five are run with the current policies. Each one has a `NVBIT_TRACE.md` in its workload folder with the capture steps and
the full results table.

## Figures (all 10 workloads)

```bash
cd simulator
env -u LD_LIBRARY_PATH python3 make_workload_figures.py
```

Each bar uses the real-GPU (NVBit) result when there is one, otherwise the model-trace baseline; the
script prints which result folder each bar comes from. SSSP uses the 4 MiB L2 run, like the other
workloads. Output in `simulator/results/figures/`:

| File | What it shows |
|---|---|
| `fig_all_vs_best_fixed.png` | Ours-SWP vs the best single size (below 0 = less traffic) |
| `fig_all_vs_paper.png` | traffic saved vs the paper's Fixed-4; gray = picking the right single size, blue = extra from the per-kernel split, light orange = missed vs the best single size |
| `fig_spmv_control.png` | SpMV only: paper, Ours-SWP, oracle and flush-only control vs best fixed; shows why the SpMV bar is hatched |
| `all_workloads.md` | the numbers and source folder behind every bar |

## What the real-GPU traces show

- **SSSP, 4 MiB L2:** a real per-kernel gain. Ours-SWP picks the oracle pair (0,1), 0.86% less traffic
  than the best single size, and about 29.5% less than the paper's setting. The flush-only control gains
  only 0.02%.
- **SSSP, 8 MiB L2 (extra check, not in the figures):** one size suits both kernels, so the split adds
  nothing; Ours-SWP picks that size. Still about 12.4% less traffic than the paper's setting.
- **SpMV:** the gain is the L2 capacity-cliff artifact: the flush-only control (-22.71%) beats the oracle
  (-16.37%). Ours-SWP gets -8.53%. Drawn hatched in the figures.
- **Jacobi:** no per-kernel gain; the paper's (4,4) is already the best size, and Ours-SWP picks it.
- **ATAX:** almost no per-kernel gain (0.08%); Ours-SWP matches the oracle. Here the paper's 4 ways is
  already the best single size.
- **BFS:** no per-kernel gain. One early decision is stuck at (4,4) because the first levels are tiny
  (+15.19% vs best fixed). Re-profiling every 8 levels brings it to +3.25%, about 10.4% less traffic than
  the paper's setting.

Main point: most of the saving vs the paper comes from choosing the right size for each workload; the
per-kernel split adds a small extra on some workloads (SSSP at 4 MiB) and nothing on others.
