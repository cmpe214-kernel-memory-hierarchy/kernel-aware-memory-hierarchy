# BFS: real-GPU NVBit trace

This trace records BFS on a real GPU with NVBit, to check the BFS model trace (`gen_bfs_trace.py`)
against hardware.

## Files

| File | What it is |
|---|---|
| `bfs.cu` | CUDA BFS: `bfs_expand_kernel` (K1) and `bfs_update_kernel` (K2), one launch each per BFS level |
| `bfs_nvbit.npz` | converted trace: web-Google, source vertex 0, 33 levels |
| `bfs_nvbit.metadata.json` | converter metadata (kernel launches, record counts) |
| `../../simulator/results/bfs_nvbit/` | simulator results, one decision |
| `../../simulator/results/bfs_nvbit_adapt8/` | simulator results, re-profiling every 8 levels |

The CUDA program reaches the same 33 levels and 600,493 vertices as the model.

Differences from the model trace: visited flags are 4-byte ints (needed for atomics; the model uses
1 byte), K1 writes a candidate list and K2 reads it, and the next frontier follows the GPU's atomic
order instead of sorted order.

## How it was captured (Google Colab, Tesla T4, NVBit 1.7.6)

Same NVBit setup as `workloads/atax/NVBIT_TRACE.md`.

```bash
nvcc -O2 -lineinfo -std=c++14 -cudart shared -arch=sm_75 workloads/bfs/bfs.cu -o bfs
./bfs workloads/pagerank/web-Google.csrbin 0          # levels=33 reached=600493
CUDA_INJECTION64_PATH=nvbit_176/nvbit_release_x86_64/tools/mem_trace/mem_trace.so \
  ./bfs workloads/pagerank/web-Google.csrbin 0 > bfs_nvbit.log 2>&1      # 1.5 GB, about 25 s
python3 tools/nvbit/convert_nvbit_trace.py --input bfs_nvbit.log --out bfs_nvbit.npz \
  --k1-pattern bfs_expand_kernel --k2-pattern bfs_update_kernel --expect-iterations 33
```

## How to run it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/bfs/bfs_nvbit.npz \
  --iters 33 --jobs 1 --no-dedupe --reverse-check --out simulator/results/bfs_nvbit
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/bfs/bfs_nvbit.npz \
  --iters 33 --jobs 1 --no-dedupe --reverse-check --adapt-every 8 --out simulator/results/bfs_nvbit_adapt8
```

## Result (baseline configuration, steady state, iterations 5-33)

| Policy | (K1,K2) | DRAM MB | vs best fixed |
|---|---|---:|---:|
| Fixed-0 = best fixed | 0,0 | 472.09 | 0.00% |
| Fixed-1 | 1,1 | 484.17 | +2.56% |
| Fixed-2 | 2,2 | 500.13 | +5.94% |
| Fixed-4 (paper) | 4,4 | 543.80 | +15.19% |
| Per-kernel oracle | 0,1 | 471.87 | -0.05% |
| Flush-only control | 0* | 472.30 | +0.04% |
| Ours-SWP, one decision | 4,4 | 543.80 | +15.19% |
| Ours-SWP, re-profiling every 8 levels | 4,4; 0,1; 0,2; 1,1; 1,1 | 487.44 | +3.25% |
| Ours-SW, re-profiling every 8 levels | 4,4; 0,0; 0,0; 0,0; 0,0 | 474.74 | +0.56% |

- Ours-SW and Ours-SWP give the same picks in forward and reverse order; the original policy does not.
- Accounting checks passed in both runs.

## What it shows

- **No per-kernel gain.** The oracle saves only 0.05% over the best single size, the same conclusion
  as the model.
- **The paper's 4-way setting costs real BFS 15%** compared with 0 tag ways (472.09 vs 543.80 MB).
- **One early decision fails.** BFS's first levels are tiny (K1 has 19 accesses at level 1), so the
  profiling window has almost no traffic and Ours-SWP keeps its starting size (4,4) for the whole run.
- **Re-profiling helps.** Re-testing every 8 levels cuts the loss to +3.25% vs best fixed, about 10%
  less traffic than the paper's setting (487.44 vs 543.80 MB). It still misses the best size: the first
  8 levels stay at (4,4), and each decision is measured on one level that does not represent the next.

## Comparison with the model trace

Same conclusion as the model: no per-kernel gain, and a single early decision hurts. The difference is
the cost of tag ways: in the model the sizes were close (best fixed (2,2)); on real addresses 4 tag ways
cost 15% more traffic than 0.
