# Kernel-Aware Dynamic Memory Hierarchy

CMPE 214 project investigating whether GPU cache resources should be partitioned differently for different kernel memory-access patterns.

The project models a GPU memory hierarchy containing:

- L2 cache
- Configurable tag cache (CTC)
- DRAM cache
- Slower backing memory

The simulator compares fixed and adaptive cache-partitioning policies across workloads with different memory-access behaviors.

## Current Project Status

The simulator core has been implemented and validated with hand-checked tests, randomized differential testing at 8, 16, and 32 L2 ways, accounting checks on every run, and an exact L2 match with the third-party simulator pycachesim.

**Final results and the report's numbers are in [`docs/FINAL_RESULTS.md`](docs/FINAL_RESULTS.md).** In short: the
original adaptive policy was trial-order dependent (different picks in 8 of 9 PageRank configurations; up to +18.8%
traffic on BFS); the proposed Ours-SWP policy is order-independent and matches the per-kernel oracle in all 9 PageRank
configurations, reducing DRAM traffic by up to 2.33% relative to the best fixed allocation and never increasing it.
On graph coloring (Shweta's trace) it equals the oracle in 4 of 6 configurations (-5.79% at baseline, where a
flush-only control is +18.4%), the clearest real tag-cache gain. SpMV's large oracle gain is an L2 capacity-cliff
artifact. Two further workloads (connected components, collaborative filtering) tested whether the gain can be predicted
from the access pattern: one prediction failed and one held only weakly. Nine workloads are final (`docs/FINAL_RESULTS.md`).

The simulator currently supports:

- Fixed CTC sizes of 0, 1, 2, and 4 ways
- Best fixed policy
- Per-kernel oracle policy
- Adaptive policy (`Ours`, original) and the improved policies `Ours-SW` and `Ours-SWP` (proposed)
- Flush-only control for the oracle pair
- Reverse trial-order validation
- Periodic adaptive re-profiling
- Configurable L2 capacity
- Configurable L2 associativity using `--l2-ways`

The default L2 configuration remains 4 MiB and 16 ways.

Run the simulator tests with:

```bash
env -u LD_LIBRARY_PATH python3 simulator/test_sim.py
```

Expected result:

```text
RESULT: ALL TESTS PASSED
```

## Workloads

### PageRank

PageRank uses the Web-Google graph in CSR format.

- Vertices: 875,713
- Edges: 5,105,039
- Dangling vertices: 136,259
- Dynamic trace length: 50 iterations
- Kernels: K1 and K2
- Trace file: `workloads/pagerank/pagerank.npz`

### BFS

BFS uses the Web-Google graph and stores one trace for each BFS level.

- Trace file: `workloads/bfs/bfs_web_google.npz`
- Dynamic trace length: 33 levels
- Generator: `workloads/bfs/gen_bfs_trace.py`

### Jacobi

Jacobi uses a 2D stencil workload.

- Trace file: `workloads/jacobi/jacobi_768.npz`
- Dynamic trace length: 12 iterations
- Generator: `workloads/jacobi/gen_jacobi_trace.py`

### SpMV

SpMV uses a sparse matrix-vector multiplication workload.

- Trace file: `workloads/spmv/spmv_32768.npz`
- Static trace repeated across simulator iterations
- Generator: `workloads/spmv/gen_spmv_trace.py`

## Adaptive Policy

The simulator compares the following policies:

- **Fixed-0, Fixed-1, Fixed-2, Fixed-4**: one CTC size is used for the entire run.
- **Best fixed**: the best result among the fixed policies.
- **Per-kernel oracle**: tries all kernel-size pairs and selects the best pair using measured traffic.
- **Ours**: the original adaptive policy; profiles each candidate CTC size on a different iteration and selects a kernel-specific pair.
- **Ours-SW**: profiles every candidate size on the same informative window from the same cache snapshot, with a switch-cost threshold.
- **Ours-SWP** (proposed): like Ours-SW, but evaluates all 16 (K1,K2) pairs directly, skips the warm-up iteration, and gives each candidate one unscored shadow warm-up iteration before scoring.
- **Flush-only control**: reproduces the oracle pair's L2 way flushes without its extra tag-cache ways.

Details: `docs/ADAPTIVE_POLICY_IMPROVEMENT.md`.

The adaptive policy can also be checked using reverse trial order:

```bash
--reverse-check
```

If the forward and reverse trials select different configurations, the workload is sensitive to profiling trial order.

## Configurable L2 Cache Organization

The simulator supports:

```bash
--l2-mb SIZE
--l2-ways WAYS
```

The number of L2 sets is calculated automatically:

```text
L2 sets = L2 capacity / (L2 ways × L2 line size)
```

For an 8 MiB L2 cache:

| L2 ways | L2 sets |
|---:|---:|
| 8 | 8192 |
| 16 | 4096 |
| 32 | 2048 |

Changing the associativity while keeping capacity fixed allows different cache organizations to be compared fairly.
The associativity must be greater than four so the largest CTC allocation still
leaves at least one L2 data way.

## PageRank Cache-Way Results (historical)

> These numbers use the original adaptive policy. Current cache-way results (all policies) are produced by
> `tools/run_pagerank_cache_matrix.sh` into `simulator/results/cacheway/` and reported in `docs/FINAL_RESULTS.md`.

The PageRank cache-way experiments used an 8 MiB L2 cache and 50 iterations.

| Configuration | Best fixed | Ours forward | Ours reverse | Oracle |
|---|---:|---:|---:|---:|
| 8 ways | 3039.59 MB | 2998.73 MB | 2984.59 MB | 2984.58 MB |
| 16 ways | 2690.22 MB | 2694.88 MB | 2628.43 MB | 2628.34 MB |
| 32 ways | 2246.15 MB | 2244.08 MB | 2246.65 MB | 2243.34 MB |

These are DRAM traffic results from the functional simulator model. They are not direct hardware speedup measurements.

The PageRank results are stored under:

```text
simulator/results/pagerank_50_8mb_8way/
simulator/results/pagerank_50_8mb_16way/
simulator/results/pagerank_50_8mb_32way/
```

## Reproducing Experiments

To rerun every experiment in the final report and draw its figures in one step:

```bash
nohup bash tools/run_all_experiments.sh > run_all.log 2>&1 &
```

See "Reproducing the Final Results and Figures" in `docs/EXPERIMENT_GUIDE.md` for the steps, run times and outputs.

General experiment instructions are available in:

```text
docs/EXPERIMENT_GUIDE.md
```

Cache set and associativity experiment details are available in:

```text
docs/CACHE_SET_WAY_EXPERIMENTS.md
```

Simulator validation information is available in:

```text
docs/SIMULATOR_VALIDATION.md
```

The PageRank cache-way matrix can be reproduced with:

```bash
./tools/run_pagerank_cache_matrix.sh
```

To rerun existing configurations:

```bash
FORCE=1 ./tools/run_pagerank_cache_matrix.sh
```

## Repository Structure

```text
.
├── README.md
├── docs/
│   ├── CACHE_SET_WAY_EXPERIMENTS.md
│   ├── EXPERIMENT_GUIDE.md
│   ├── JACOBI_SPMV_WORKLOADS.md
│   └── SIMULATOR_VALIDATION.md
├── simulator/
│   ├── ctc_core.cpp
│   ├── ctcsim.py
│   ├── ref_model.py
│   └── test_sim.py
├── tests/
│   ├── simulator/
│   └── workloads/
├── tools/
│   └── run_pagerank_cache_matrix.sh
└── workloads/
    ├── bfs/
    ├── jacobi/
    ├── pagerank/
    └── spmv/
```

## Experiment Output

Each simulator run produces:

```text
summary.csv
summary.json
ours_iterations.csv
traffic.png
```

The terminal output should also be saved as a log file.

All experiment results should be stored under:

```text
simulator/results/
```

Use descriptive output names that include:

- Workload name
- Iteration count
- L2 capacity
- L2 associativity

For example:

```text
simulator/results/jacobi_12_8mb_16way/
simulator/results/spmv_50_8mb_16way/
```

## Reproducibility Information

For every experiment, record:

- Workload name
- Input trace
- Input size
- Number of iterations
- L2 capacity
- L2 associativity
- Simulator options
- Best fixed policy
- Adaptive policy
- Oracle policy
- DRAM traffic
- Whether forward and reverse selections match
- Machine memory and CPU information when relevant

## Original Project Plan

The original project plan used a five-week schedule.

| Week | Dates | Amina | Shweta | Shrivaikunth |
|---|---|---|---|---|
| 1 | Oct 24–30 | Write PageRank in CUDA and test NVBit | Build the L2/CTC/DRAM-cache simulator | Create hand-checked test traces and record configuration settings |
| 2 | Oct 31–Nov 6 | Collect PageRank traces | Add CTC switching cost and warm-up processing | Check expected simulator results |
| 3 | Nov 7–13 | Run fixed CTC experiments | Run the offline oracle experiment | Generate result graphs |
| 4 | Nov 14–20 | Add the dynamic policy | Fix simulator bugs and connect the policy | Run all policies and reverse-order tests |
| 5 | Nov 21–30 | Report, cleanup, and slides | Report, cleanup, and slides | Report, cleanup, and slides |

## Team

CMPE 214 project team.
