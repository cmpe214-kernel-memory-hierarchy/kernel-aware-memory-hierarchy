# Experiment Guide

This guide explains how to run the simulator workloads and save reproducible results.

## Run from the Repository Root

```bash
cd ~/Desktop/214/project/kernel-aware-memory-hierarchy
```

## Verify the Simulator

Run the simulator unit tests before starting experiments:

```bash
env -u LD_LIBRARY_PATH python3 simulator/test_sim.py
```

The expected result is:

```text
RESULT: ALL TESTS PASSED
```

## Available Workloads

The required trace files are:

```text
workloads/pagerank/pagerank.npz
workloads/bfs/bfs_web_google.npz
workloads/jacobi/jacobi_768.npz
workloads/spmv/spmv_32768.npz
```

## Cache Configuration

The simulator keeps the total L2 capacity fixed and allows the associativity to change.

For an 8 MiB L2 cache:

| L2 ways | L2 sets |
|---:|---:|
| 8 | 8192 |
| 16 | 4096 |
| 32 | 2048 |

The cache organization can be selected with:

```bash
--l2-mb 8 --l2-ways 8
```

The default associativity is 16 ways.

## PageRank Cache-Way Matrix

The PageRank automation script runs the 8 MiB cache with 8, 16, and 32 ways:

```bash
./tools/run_pagerank_cache_matrix.sh
```

Existing results are skipped. To rerun all configurations:

```bash
FORCE=1 ./tools/run_pagerank_cache_matrix.sh
```

The results are saved under:

```text
simulator/results/pagerank_50_8mb_8way/
simulator/results/pagerank_50_8mb_16way/
simulator/results/pagerank_50_8mb_32way/
```

## Running BFS

BFS contains 33 dynamic traces:

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/bfs/bfs_web_google.npz \
  --iters 33 \
  --jobs 1 \
  --reverse-check \
  --l2-mb 8 \
  --l2-ways 16 \
  --out simulator/results/bfs_33_8mb_16way \
  > simulator/results/bfs_33_8mb_16way.log 2>&1
```

## Running Jacobi

Jacobi contains 12 dynamic traces:

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/jacobi/jacobi_768.npz \
  --iters 12 \
  --jobs 1 \
  --reverse-check \
  --l2-mb 8 \
  --l2-ways 16 \
  --out simulator/results/jacobi_12_8mb_16way \
  > simulator/results/jacobi_12_8mb_16way.log 2>&1
```

## Running SpMV

SpMV uses a static trace. It can be repeated for 50 iterations:

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/spmv/spmv_32768.npz \
  --iters 50 \
  --jobs 1 \
  --reverse-check \
  --l2-mb 8 \
  --l2-ways 16 \
  --out simulator/results/spmv_50_8mb_16way \
  > simulator/results/spmv_50_8mb_16way.log 2>&1
```

## Testing Different Associativities

To compare 8, 16, and 32 ways, repeat the workload command with:

```bash
--l2-ways 8
```

```bash
--l2-ways 16
```

```bash
--l2-ways 32
```

Use a different output directory for every configuration.

For example:

```text
simulator/results/jacobi_12_8mb_8way/
simulator/results/jacobi_12_8mb_16way/
simulator/results/jacobi_12_8mb_32way/
```

## Generated Output

Each simulator run creates:

```text
summary.csv
summary.json
ours_iterations.csv
traffic.png
```

The terminal output should also be saved as a `.log` file.

The summary reports:

- Best fixed policy
- Per-kernel oracle policy
- Adaptive policy selected by Ours
- DRAM traffic
- SCM traffic
- Forward and reverse trial selections
- Whether trial-order selections match

## Interpreting the Results

Use the steady-state section for the main comparison because it excludes the initial profiling trials.

Compare:

1. Best fixed policy
2. Ours
3. Per-kernel oracle
4. Forward and reverse trial selections

If forward and reverse selections differ, report that the adaptive policy is sensitive to trial order for that workload and configuration.

## Saving Results

All experiment outputs must be saved under:

```text
simulator/results/
```

Use descriptive names that include the workload, iteration count, L2 capacity, and associativity.
