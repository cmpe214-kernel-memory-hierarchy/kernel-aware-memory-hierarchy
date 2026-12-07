# SSSP: real-GPU NVBit trace

## How it was captured (Google Colab, Tesla T4, NVBit 1.7.6)

Same NVBit setup as `workloads/atax/NVBIT_TRACE.md`.

```bash
nvcc -O2 -lineinfo -std=c++14 -cudart shared -arch=sm_75 workloads/sssp/sssp.cu -o sssp
./sssp workloads/pagerank/web-Google.csrbin 12 0
# vertices=875713 edges=5105039 source=0 iterations=12 changed_iterations=12 reached=468054
CUDA_INJECTION64_PATH=nvbit_176/nvbit_release_x86_64/tools/mem_trace/mem_trace.so \
  ./sssp workloads/pagerank/web-Google.csrbin 12 0 > sssp_nvbit.log 2>&1   # 52 GB, about 21 min
python3 tools/nvbit/convert_nvbit_trace.py --input sssp_nvbit.log --out sssp_nvbit.npz \
  --k1-pattern sssp_relax_kernel --k2-pattern sssp_update_kernel --expect-iterations 12   # about 27 min
```

Accesses per iteration: K1 13,097,565 cache lines (every iteration); K2 54,742 to 109,468 (K2 writes only
distances that changed). In K1 each thread walks its own vertex's edge list, so the 32 threads of a warp
read 32 different places in memory at once.

Weights are `1 + (e % 7)`. Distances still changed in all 12 iterations; pull-style SSSP reads every
vertex every iteration, so K1's accesses are the same each iteration.

## How to run it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/sssp/sssp_nvbit.npz \
  --iters 12 --jobs 1 --no-dedupe --reverse-check --out simulator/results/sssp_nvbit_l2_4mb
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/sssp/sssp_nvbit.npz \
  --iters 12 --jobs 1 --no-dedupe --reverse-check --l2-mb 8 --out simulator/results/sssp_nvbit_l2_8mb
```

## Results (steady state, iterations 5-12)

**4 MiB L2**

| Policy | (K1,K2) | DRAM MB | vs best fixed |
|---|---|---:|---:|
| Fixed-0 = best fixed | 0,0 | 1802.09 | 0.00% |
| Fixed-4 (paper) | 4,4 | 2535.26 | +40.68% |
| Per-kernel oracle | 0,1 | 1786.66 | -0.86% |
| Flush-only control | 0* | 1801.71 | -0.02% |
| Ours-SWP | 0,1 | 1786.66 | -0.86% |

**8 MiB L2**

| Policy | (K1,K2) | DRAM MB | vs best fixed |
|---|---|---:|---:|
| Fixed-1 = best fixed | 1,1 | 620.40 | 0.00% |
| Fixed-4 (paper) | 4,4 | 707.92 | +14.11% |
| Per-kernel oracle | 1,1 | 620.40 | 0.00% |
| Ours-SWP | 1,1 | 620.40 | 0.00% |

Ours-SWP gives the same pick in forward and reverse order at both sizes. Accounting checks passed.

## What it shows

- **A real per-kernel gain at 4 MiB:** Ours-SWP picks (0,1), the oracle pair, 0.86% less traffic than the
  best single size. The flush-only control gains only 0.02%, so this is not an L2 artifact.
- **No per-kernel gain at 8 MiB:** one size, (1,1), suits both kernels, and Ours-SWP picks it.
- **Far less traffic than the paper's 4-way setting:** about 29.5% less at 4 MiB (1786.66 vs 2535.26 MB)
  and about 12.4% less at 8 MiB (620.40 vs 707.92 MB). Most of this comes from choosing the right size.
- SSSP has the same kernel shape as PageRank (one kernel reads all over the graph, one streams).
