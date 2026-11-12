# Simulator Validation

## Purpose

This document records the validation of the kernel-aware L2/CTC/DRAM-cache simulator before using it for the final workloads.

## Validation branch

`amina/simulator-validation`

## 1. Simulator core validation

Command:

```bash
cd simulator
env -u LD_LIBRARY_PATH python3 test_sim.py
```

Result:

```text
RESULT: ALL TESTS PASSED
```

The built-in tests covered:

- L2 reads and repeated reads;
- CTC tag-hit behavior;
- dirty L2 data flushing;
- dirty CTC tag-entry flushing;
- dirty L2 eviction and write-back;
- switching-cost accounting;
- randomized differential testing.

The randomized test compared the C++ core with the independent Python reference model across:

- 40 random configurations;
- 22 traffic counters;
- dirty data and tag profiles.

## 2. Static workload test: 02_capacity_miss

Command:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/02_capacity_miss.npz \
  --iters 50 \
  --jobs 1 \
  --reverse-check \
  --out results/02_capacity_miss_50
```

Observations:

- The trace loaded successfully.
- The workload was identified as static.
- K1 contained 40,000 accesses.
- K2 contained 40,000 accesses.
- Best fixed selected `(4,4)`.
- Ours tied with best fixed in steady state.
- Ours was approximately 0.45% worse in the all-iterations window because the profiling trials add overhead.
- The forward trial order selected `(4,4)`.
- The reverse trial order selected `(2,2)`.

This indicates order-dependent adaptive-policy selection and requires further investigation.

## 3. Static workload test: 03_read_write_capacity

Command:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/03_read_write_capacity.npz \
  --iters 50 \
  --jobs 1 \
  --reverse-check \
  --out results/03_read_write_capacity_50
```

Observations:

- The trace loaded successfully.
- The workload was identified as static.
- K1 contained 80,000 accesses.
- K2 contained 40,000 accesses.
- Best fixed selected `(4,4)`.
- The per-kernel oracle selected `(0,4)`.
- Ours selected `(2,4)`.
- Ours was approximately 0.09% better than best fixed in steady state.
- The reverse trial order selected the same pair `(2,4)` for this test.

## Known issues

1. A zero-baseline case can cause a `ZeroDivisionError` when the simulator calculates percentage improvement. The simulator should report `N/A` when the baseline traffic is zero.

2. The adaptive `run_ours()` function creates one mutable cache state and reuses it across all trial configurations. Therefore, each trial may start from a different cache state. This can make the selected policy depend on trial order.

3. The adaptive-policy behavior must be clarified before final workload results are used.

## Current conclusion

The simulator core passed the available hand-checked and randomized differential tests. Initial end-to-end static tests also ran successfully. However, the adaptive-policy selection and zero-baseline reporting still require correction or documentation before final benchmark experiments.

## PageRank 40-Iteration Validation

A graph-based PageRank memory trace was generated from the Web-Google graph. The simulator completed a 40-iteration forward run using one job.

The steady-state results cover iterations 5–40.

| Policy | Allocation | DRAM traffic |
|---|---:|---:|
| Best fixed | `(0,0)` | 24,793.44 MB |
| Ours | `(0,1)` | 24,739.51 MB |
| Oracle | `(0,4)` | 24,736.55 MB |

The adaptive policy used 0.22% less DRAM traffic than the best fixed policy and was very close to the oracle result. The adaptive policy selected `(K1,K2) = (0,1)`.

The full 50-iteration run was attempted but was terminated by the VM's memory protection. The 40-iteration run completed successfully, using approximately 10.7 GB of memory. A reverse-order check has not yet been run for this PageRank experiment.
