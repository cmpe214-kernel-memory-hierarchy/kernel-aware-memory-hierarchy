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
amina/pagerank-40-results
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
- 22 traffic counters;
- Dirty data profiles;
- Dirty tag profiles.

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

The simulator is ready for additional workload experiments. The remaining limitation is the memory required for the full 50-iteration PageRank run on the current virtual machine.

## 6. PageRank 40-Iteration Validation

A graph-based PageRank memory trace was generated from the Web-Google graph.

The trace models the following kernels:

- `dangling_kernel`;
- `gather_kernel`;
- `update_kernel`.

The simulator completed a 40-iteration forward run using one job.

The steady-state results cover iterations 5–40.

| Policy | Allocation | DRAM traffic |
|---|---:|---:|
| Best fixed | `(0,0)` | 24,793.44 MB |
| Ours | `(0,1)` | 24,739.51 MB |
| Oracle | `(0,4)` | 24,736.55 MB |

The adaptive policy used 0.22% less DRAM traffic than the best fixed policy and was very close to the oracle result.

The adaptive policy selected:

```text
(K1,K2) = (0,1)
```

This indicates that K1 did not benefit from additional CTC allocation, while K2 benefited slightly from receiving one CTC way.

The full 50-iteration run was attempted but was terminated by the VM's memory protection. The 40-iteration forward run completed successfully, using approximately 10.7 GB of memory.

### Trimmed 40-Iteration Trace

To reduce memory usage, the first 40 entries from the original PageRank trace were saved as:

```text
workloads/pagerank/pagerank_40.npz
```

The original 50-entry trace was not modified.

The trimmed trace was created using:

```python
import numpy as np

src = "workloads/pagerank/pagerank.npz"
dst = "workloads/pagerank/pagerank_40.npz"

z = np.load(src, allow_pickle=True)
trimmed = {key: z[key][:40] for key in z.files}
np.savez_compressed(dst, **trimmed)
```

The resulting file contains 40 entries for each kernel trace:

```text
k1_addr (40,)
k1_wr (40,)
k2_addr (40,)
k2_wr (40,)
```

### PageRank Reverse-Order Check

The reverse-order check using the trimmed 40-iteration trace completed successfully.

The forward and reverse runs selected the same allocation:

```text
(K1,K2) = (0,1)
```

Forward DRAM traffic was:

```text
24,739.51 MB
```

Reverse DRAM traffic was:

```text
24,739.61 MB
```

The difference was only:

```text
0.10 MB
```

This confirms that the adaptive PageRank decision was not dependent on the trial order for the 40-iteration trace.

### PageRank Forward Command

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/pagerank/pagerank.npz \
  --iters 40 \
  --jobs 1 \
  --out simulator/results/pagerank_40_forward
```

### PageRank Reverse-Check Command

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/pagerank/pagerank_40.npz \
  --iters 40 \
  --jobs 1 \
  --reverse-check \
  --out simulator/results/pagerank_40_reverse_trimmed
```

The PageRank result files are stored in:

```text
simulator/results/pagerank_40_forward/
simulator/results/pagerank_40_reverse_trimmed/
```

The 40-iteration PageRank results are simulator memory-traffic results. They do not measure numerical PageRank convergence.
