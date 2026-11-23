# Robustness Sweeps and the Flush-Only Control

This document answers two questions a reviewer will ask about the simulator results:

1. **Is the per-kernel oracle's gain on SpMV a real benefit of kernel-aware tag caching?**
2. **Do the conclusions depend on the model's simplifying assumptions?**

All numbers are steady-state DRAM traffic (iterations 5 to N) from the functional traffic model, relative to the
best fixed policy in the same configuration. The traces are the committed model-generated traces.

## 1. Changes to the simulator

### 1.1 Flush-only control (`Flush-only control` row)

When the oracle picks different CTC sizes for the two kernels, `ctcsim.py` now also runs a control
(`run_flush_control()`):

- both kernels run with `min(k1,k2)` CTC ways, so the control never gets the extra tag-cache ways;
- wherever the oracle pair grows the CTC before a kernel, the control switches to the larger size and straight back,
  which flushes **exactly the same L2 data ways** (dirty lines are written back and charged to the switch bucket).

If the control matches the oracle, the oracle's gain comes from periodically flushing L2 ways, not from caching tags.
Disable it with `--no-flush-control`. Test K in `test_sim.py` checks that the control equals the plain pair when
`k1 == k2` and that it flushes data ways without ever hitting in the CTC.

### 1.2 Best fixed and oracle are selected on the reported window

Previously, best fixed and the oracle were chosen on the **all-iterations** window but compared with Ours on the
**steady** window. They are now chosen on the steady window by default, so every policy is ranked on the same
iterations (`--select-window all` restores the old behaviour; with no steady window it falls back to all). In the
reruns of SpMV and BFS no pick changed. The selection window is printed and saved in `summary.json`.

### 1.3 Build fix

`libctc.so` is no longer tracked by git (it is built automatically from `ctc_core.cpp`). The rebuild check now also
hashes the library itself, so restoring an old `libctc.so` (for example with `git checkout`) can no longer load a
library built from older source.

## 2. The SpMV oracle gain is an L2 capacity-cliff artifact

The SpMV trace touches 4.4 MiB, just above the 4 MiB L2. With LRU, a reused working set slightly larger than the
cache thrashes, so almost every reuse misses. Flushing two L2 ways once per iteration breaks the thrashing.

**Flush-only control, baseline configuration:**

| Policy | Allocation | Steady DRAM traffic | vs best fixed |
|---|---|---:|---:|
| Best fixed | (2,2) | 50.84 MB | 0.00% |
| Per-kernel oracle | (0,2) | 12.70 MB | -75.02% |
| Flush-only control | k=0 + the oracle's flushes | 11.24 MB | **-77.90%** |
| Ours | (2,0) | 50.91 MB | +0.15% |

The control, which has **no** tag-cache benefit, does slightly better than the oracle. The oracle's gain is
explained entirely by the way flushes.

**Input-size sweep (4 MiB, 16-way L2):**

| Rows | Footprint | Best fixed | Oracle | Oracle vs best fixed | Ours |
|---:|---:|---|---|---:|---:|
| 16,384 | 2.2 MiB | (0,0) 0.00 MB | (0,0) | n/a (fits in L2) | 0.00 MB |
| 24,576 | 3.3 MiB | (0,0) 0.00 MB | (0,0) | n/a (fits in L2) | 0.43 MB |
| **32,768** | **4.4 MiB** | (2,2) 50.84 MB | (0,2) | **-75.02%** | 50.91 MB |
| 40,960 | 5.5 MiB | (2,2) 63.91 MB | (2,2) | 0.00% | 63.91 MB |
| 65,536 | 8.8 MiB | (1,1) 102.95 MB | (1,1) | 0.00% | 102.96 MB |

The large oracle gain appears **only** at the size just above the L2 capacity. With the default input at a 2 MiB L2
(footprint 2.2x the cache), the oracle equals best fixed (`(1,1)`, +0.00%).

**Conclusion for the report:** the SpMV oracle result should be reported as an LRU capacity-cliff effect that a
flush-only control reproduces, not as evidence for kernel-aware tag-cache partitioning. A thrash-resistant
replacement policy would obtain the same benefit.

Reproduce the size sweep:

```bash
python3 workloads/spmv/gen_spmv_trace.py --rows 40960 --out /tmp/spmv_40960.npz
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace /tmp/spmv_40960.npz \
  --iters 12 --jobs 2 --reverse-check --out simulator/results/robustness/spmv_size/rows_40960
```

## 3. Robustness of the conclusions

`tools/run_robustness.py` reruns each workload with one assumption changed at a time:

- DRAM-cache size 25% or 50% of the footprint (default 37.5%);
- `--write-fetch` (an L2 write miss fetches the line; default is write-validate);
- a different L2 capacity.

```bash
env -u LD_LIBRARY_PATH python3 tools/run_robustness.py --workloads spmv jacobi bfs --jobs 2
```

| Workload | Config | Fixed sizes, best to worst | Best fixed | Ours fwd | Ours rev | Fwd = rev | Oracle | Flush control |
|---|---|---|---|---:|---:|---|---:|---:|
| SpMV | baseline | 2<1<4<0 | (2,2) 50.84 MB | +0.15% | +0.13% | yes | (0,2) -75.02% | -77.90% |
| SpMV | DC 25% | 2<1<4<0 | (2,2) 50.83 MB | +0.16% | +0.15% | yes | (0,2) -77.34% | -81.04% |
| SpMV | DC 50% | 2<1<4<0 | (2,2) 50.30 MB | +0.43% | +0.28% | yes | (0,2) -78.28% | -80.92% |
| SpMV | write-fetch | 1<2<4<0 | (1,1) 50.86 MB | +0.50% | +0.48% | yes | (0,2) -75.03% | -77.91% |
| SpMV | L2 2 MiB | 1<2<4<0 | (1,1) 51.48 MB | +0.01% | +0.01% | yes | (1,1) +0.00% | - |
| SpMV | L2 4.5 MiB | (fits) | (0,0) 0 MB | - | - | yes | (0,0) | - |
| Jacobi | baseline | 2<4<1<0 | (2,2) 80.54 MB | +0.14% | +0.78% | **no** | (2,2) +0.00% | - |
| Jacobi | DC 25% | 4<2<1<0 | (4,4) 100.41 MB | +0.00% | -0.00% | yes | (4,4) +0.00% | - |
| Jacobi | DC 50% | 4<2<1<0 | (4,4) 82.12 MB | +0.00% | -0.02% | **no** | (4,4) +0.00% | - |
| Jacobi | write-fetch | 2<1<4<0 | (2,2) 110.29 MB | +0.00% | -0.01% | yes | (2,2) +0.00% | - |
| Jacobi | L2 2 MiB | 4<2<1<0 | (4,4) 80.54 MB | +0.14% | +0.01% | **no** | (4,4) +0.00% | - |
| BFS | baseline | 2<1<4<0 | (2,2) 135.31 MB | **+18.83%** | +2.17% | **no** | (2,4) -0.01% | +0.19% |
| BFS | DC 25% | 2<1<4<0 | (2,2) 140.68 MB | **+18.74%** | +1.92% | **no** | (2,4) -0.01% | +0.18% |
| BFS | DC 50% | 2<1<4<0 | (2,2) 128.44 MB | **+18.54%** | +2.22% | **no** | (2,4) -0.01% | +0.21% |
| BFS | write-fetch | 2<1<4<0 | (2,2) 142.99 MB | **+18.43%** | +0.73% | **no** | (2,4) -0.02% | +0.46% |
| BFS | L2 2 MiB | 1<2<4<0 | (1,1) 144.30 MB | **+16.84%** | +7.83% | **no** | (1,2) -0.04% | +0.18% |
| BFS | L2 8 MiB | 1<2<4<0 | (1,1) 128.20 MB | **+17.61%** | +3.57% | **no** | (1,2) -0.03% | +0.03% |

The full table, with end-of-run flush sizes, is in `simulator/results/robustness/robustness_spmv_jacobi_bfs.md`.
The table now also has `sw_*` and `swp_*` columns for the improved policies, Ours-SW and Ours-SWP; see
`docs/ADAPTIVE_POLICY_IMPROVEMENT.md`. PageRank's sweep is in `simulator/results/robustness/robustness_pagerank.md`.
Each run's `summary.json`, `summary.csv`, and `run.log` are under `simulator/results/robustness/<workload>/<config>/`.

### What holds in every configuration

- **Fixed-0 is always the worst or near-worst fixed size** whenever traffic exists: probing DRAM for every tag
  lookup is expensive.
- **SpMV:** Ours is within 0.5% of best fixed and never better; the oracle gain appears in every configuration at
  the 4 MiB L2 and is always matched or beaten by the flush-only control. At 2 MiB it disappears.
- **Jacobi:** the oracle always equals a fixed size (+0.00%), so per-kernel adaptation has no opportunity. Ours'
  forward and reverse picks still disagree in 3 of 5 configurations.
- **BFS:** the oracle is at most 0.04% better than best fixed. The current forward-order Ours picks `(0,0)` and is
  **17-19% worse** than best fixed in every configuration; reverse order is 0.7-7.8% worse.
- **End-of-run flush** traffic is at most 0.6 MB in every run.

### What this means for the adaptive policy

Across workloads and assumptions, the opportunity for per-kernel CTC adaptation is small (oracle within 0.04% of best
fixed on BFS and Jacobi; SpMV's large oracle gain is a flushing artifact). The current adaptive policy's errors,
especially the consistent +17-19% on BFS, come from trial-order bias: candidates are profiled on different BFS levels.
This is the problem the Nov 23-24 same-iteration profiling change targets.

## 4. PageRank (to run on a machine with about 16 GB RAM)

PageRank was not swept here: loading the 50-iteration trace needs about 16 GB of RAM. On a machine that has it:

```bash
env -u LD_LIBRARY_PATH python3 tools/run_robustness.py --workloads pagerank --jobs 2
```

This runs the baseline (8 MiB L2), DRAM-cache 25%/50%, write-fetch, and 4 MiB / 16 MiB L2 configurations, and
writes `simulator/results/robustness/robustness_pagerank.{csv,md}`. Use `--jobs 1` if memory is tight. Results
already written are reused; add `--force` to rerun.
