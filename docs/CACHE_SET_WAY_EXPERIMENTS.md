# Cache Set and Way Experiments

## Purpose

This document records experiments comparing different L2 cache organizations while keeping the total L2 capacity fixed at 8 MiB.

The simulator was extended with the `--l2-ways` option. The default remains 16 ways.

## Simulator Change

The L2 set count is calculated as:

```text
L2 sets = L2 capacity / (L2 ways × L2 line size)
```

The tested configurations use:

- 8 MiB total L2 capacity;
- 128-byte L2 lines;
- CTC candidates of 0, 1, 2, and 4 ways;
- one simulator job;
- forward and reverse adaptive-policy checks.

The simulator core tests passed after the change. The randomized differential
test now compares the C++ core with the independent Python reference model at
8, 16, and 32 ways:

```text
RESULT: ALL TESTS PASSED
```

## PageRank Experiment

### Current results (final, November 22, 2026)

All policies, 8 MiB L2, 50 iterations, steady state (iterations 5-50) relative to best fixed. Produced by
`tools/run_pagerank_cache_matrix.sh` into `simulator/results/cacheway/`.

| L2 ways | L2 sets | Best fixed | Oracle | Ours fwd / rev | Ours-SW | **Ours-SWP** |
|---:|---:|---|---:|---|---:|---:|
| 8 | 8,192 | (0,0) 3,039.59 MB | (0,1) -1.81% | (0,2) -1.34% / (0,1) -1.81% | (0,1) -1.81% | **(0,1) -1.81%** |
| 16 | 4,096 | (0,0) 2,690.22 MB | (0,1) -2.30% | (1,2) +0.17% / (0,1) -2.30% | (1,2) +0.20% | **(0,1) -2.30%** |
| 32 | 2,048 | (1,1) 2,246.15 MB | (1,4) -0.12% | (1,2) -0.09% / (1,1) +0.02% | (1,1) +0.00% | **(1,4) -0.12%** |

- Higher associativity lowers PageRank's traffic: best fixed falls 26% from 8 to 32 ways.
- The per-kernel opportunity is largest at 16 ways and nearly vanishes at 32 ways.
- Ours-SWP matches the oracle at every associativity, in both candidate orders; the original policy's forward and
  reverse picks differ at all three.
- Best-fixed values are identical to the historical runs below; only the adaptive columns changed.

### Historical results (original policy only)

> Kept for reference; produced before the improved policies and the steady-window selection of best fixed and oracle.

The PageRank trace contains 50 dynamic iteration traces generated from the Web-Google graph.

The experiments used:

- 8 MiB total L2 capacity;
- 128-byte L2 lines;
- 8, 16, and 32 L2 ways;
- one simulator job;
- forward and reverse adaptive-policy checks.

The values below are steady-state DRAM traffic for iterations 5–50.

| L2 capacity | L2 ways | L2 sets | Best fixed | Ours forward | Ours reverse | Oracle |
|---|---:|---:|---:|---:|---:|---:|
| 8 MiB | 8 | 8,192 | 3,039.59 MB | 2,998.73 MB | 2,984.59 MB | 2,984.58 MB |
| 8 MiB | 16 | 4,096 | 2,690.22 MB | 2,694.88 MB | 2,628.43 MB | 2,628.34 MB |
| 8 MiB | 32 | 2,048 | 2,246.15 MB | 2,244.08 MB | 2,246.65 MB | 2,243.34 MB |

### Adaptive Allocations

| L2 ways | Best fixed | Ours forward | Ours reverse | Oracle |
|---:|---:|---:|---:|---:|
| 8 | `(0,0)` | `(0,2)` | `(0,1)` | `(0,1)` |
| 16 | `(0,0)` | `(1,2)` | `(0,1)` | `(0,1)` |
| 32 | `(1,1)` | `(1,2)` | `(1,1)` | `(1,4)` |

### Findings

- All three 8 MiB cache organizations completed successfully.
- Increasing associativity reduced modeled PageRank DRAM traffic.
- Best-fixed traffic decreased from 3,039.59 MB with 8 ways to 2,246.15 MB with 32 ways.
- The 32-way configuration had the lowest best-fixed traffic.
- Forward and reverse adaptive selections differed for all three configurations.
- Trial-order sensitivity remains in the adaptive policy.
- These are functional simulator traffic results, not direct hardware speedup measurements.

### Stored Results (historical)

```text
simulator/results/pagerank_50_8mb_8way/
simulator/results/pagerank_50_8mb_16way/
simulator/results/pagerank_50_8mb_32way/
```

The execution logs are:

```text
simulator/results/pagerank_50_8mb_8way.log
simulator/results/pagerank_50_8mb_16way.log
simulator/results/pagerank_50_8mb_32way.log
```

## Future Workloads

Additional cache set/way experiments will be documented below:

- BFS;
- Jacobi;
- SpMV;
- CNN convolution.

The current Jacobi and SpMV traces have approximately 4.5 MiB active
footprints. They should use a 4 MiB L2 for meaningful steady-state comparisons.
With an 8 MiB L2, both working sets fit after warm-up and the steady-state
baseline becomes zero. An 8 MiB experiment requires larger traces.

## Reproducing the Experiments

The current version of the matrix writes to `simulator/results/cacheway/pagerank_50_8mb_{8,16,32}way/` and reports
all policies. `tools/run_all_experiments.sh` runs it as step 5.

From the repository root:

```bash
./tools/run_pagerank_cache_matrix.sh
```

This runs PageRank with an 8 MiB L2 cache using 8, 16, and 32 ways.

Existing results are skipped. To rerun all configurations:

```bash
FORCE=1 ./tools/run_pagerank_cache_matrix.sh
```

Results are saved under:

```text
simulator/results/pagerank_50_8mb_8way/
simulator/results/pagerank_50_8mb_16way/
simulator/results/pagerank_50_8mb_32way/
```

Each run generates:

- `summary.csv`
- `summary.json`
- `ours_iterations.csv`
- `traffic.png`

## Testing Other Workloads

Use `simulator/ctcsim.py` directly. Change the trace path, iteration count, cache size, associativity, and output directory as needed.

### BFS

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/bfs/bfs_web_google.npz \
  --iters 33 \
  --jobs 1 \
  --reverse-check \
  --l2-mb 8 \
  --l2-ways 16 \
  --out simulator/results/bfs_33_8mb_16way
```

### Jacobi

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/jacobi/jacobi_768.npz \
  --iters 12 \
  --jobs 1 \
  --reverse-check \
  --l2-mb 4 \
  --l2-ways 16 \
  --out simulator/results/jacobi_12_4mb_16way
```

### SpMV

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/spmv/spmv_32768.npz \
  --iters 50 \
  --jobs 1 \
  --reverse-check \
  --l2-mb 4 \
  --l2-ways 16 \
  --out simulator/results/spmv_50_4mb_16way
```

The simulator reports the best fixed policy, per-kernel oracle, adaptive policy, DRAM traffic, and forward/reverse trial selections.
