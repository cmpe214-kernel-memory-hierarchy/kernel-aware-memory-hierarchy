# Simulator Validation

## Purpose

This document records the validation of the kernel-aware L2/CTC/DRAM-cache simulator before using it for final workload experiments.

## Branches and Artifacts

The simulator fixes were developed on:

```text
amina/simulator-validation-work
```

That branch was merged into `main`.

The PageRank validation results were developed on:

```text
amina/pagerank-50-validation
```

## 1. Simulator Core Validation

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
- Dirty L2 data flushing;
- Dirty CTC tag-entry flushing;
- Dirty L2 eviction and write-back;
- Switching-cost accounting;
- Randomized differential testing.

The randomized test compared the C++ core with the independent Python reference model across:

- 40 random configurations;
- 8-, 16-, and 32-way L2 organizations;
- 22 traffic counters;
- Dirty data profiles;
- Dirty tag profiles.

The simulator also rejects an L2 associativity of four or fewer ways because
the largest CTC allocation reserves four ways and must leave at least one data
way.

## 2. Static Workload Test: `02_capacity_miss`

Command:

```bash
cd simulator

env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace ../tests/simulator/basic/02_capacity_miss.npz \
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
- Ours selected `(2,2)`.
- Ours matched the best fixed policy in steady state.
- Ours was approximately 0.45% worse in the all-iterations window because the profiling trials added overhead.
- The reverse trial order also selected `(2,2)`.
- The forward and reverse selections were the same.

This confirms that the independent adaptive-trial-state fix removed the earlier order-dependent selection for this test.

## 3. Static Workload Test: `03_read_write_capacity`

Command:

```bash
cd simulator

env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace ../tests/simulator/basic/03_read_write_capacity.npz \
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
- Ours was approximately 0.09% better than the best fixed policy in steady state.
- The reverse trial order selected the same pair `(2,4)`.

## 4. Fixes Applied

### Zero-Baseline Reporting

A zero-baseline case previously caused a `ZeroDivisionError` when calculating percentage improvement.

This was fixed so that the simulator reports:

```text
N/A
```

when the baseline traffic is zero.

### Independent Adaptive Profiling States

The adaptive `run_ours()` function previously reused one mutable cache state across all trial configurations. Therefore, one trial could inherit the cache state left by the previous trial.

This was fixed so that every candidate configuration is evaluated from the same cache-state snapshot.

The fix was validated using:

- Hand-checked simulator tests;
- Randomized differential testing;
- Forward and reverse trial-order comparisons.

## 5. Current Simulator Conclusion

The simulator core passed the available hand-checked and randomized differential tests.

The zero-baseline reporting issue and adaptive profiling trial-state issue were fixed.

The corrected adaptive policy produced consistent forward and reverse selections for the tested static workloads.

The simulator is ready for additional workload experiments. The initial 8-GB VM could not complete the full 50-iteration PageRank run. After increasing the VM to approximately 16 GB of RAM and 5 virtual CPUs, both the forward and reverse 50-iteration runs completed successfully.

## PageRank 50-Iteration Validation

A graph-based PageRank memory trace was generated from the Web-Google graph. The trace contains 50 dynamic iteration traces.

The simulator completed both a 50-iteration forward run and a 50-iteration reverse-order validation using one job.

The steady-state results cover iterations 5–50.

| Policy | Allocation | DRAM traffic |
|---|---:|---:|
| Best fixed | `(0,0)` | 31,680.50 MB |
| Ours | `(0,1)` | 31,611.61 MB |
| Oracle | `(0,4)` | 31,607.81 MB |

The adaptive policy selected `(K1,K2) = (0,1)`.

Compared with the best fixed policy, Ours reduced steady-state DRAM traffic by approximately 0.22%. Ours was only 3.80 MB higher than the oracle, a difference of approximately 0.012%.

The reverse-order run also selected `(K1,K2) = (0,1)`. Its steady-state DRAM traffic was 31,611.71 MB, only 0.10 MB different from the forward run.

This confirms that the adaptive policy selected the same configuration regardless of trial order for this PageRank workload.

The forward results are stored in:

`simulator/results/pagerank_50_new_machine/`

The reverse-order results are stored in:

`simulator/results/pagerank_50_reverse_new_machine/`







