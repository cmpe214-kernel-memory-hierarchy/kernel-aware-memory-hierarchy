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
