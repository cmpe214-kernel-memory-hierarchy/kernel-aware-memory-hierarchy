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

## 5. Simulator Conclusion (before the November 21-22 changes)

> **Status: historical.** Sections 5 and "PageRank 50-Iteration Validation" describe the state before the accounting
> checks, the pycachesim cross-check and the improved policies. They remain accurate for what they tested. The current
> validation evidence is section 6; current policy results are in `docs/ADAPTIVE_POLICY_IMPROVEMENT.md` and
> `docs/FINAL_RESULTS.md`.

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

This confirms that the adaptive policy selected the same configuration regardless of trial order for this PageRank workload **at a 4 MiB L2**. With the 8 MiB L2 used for the final PageRank results, the original policy's forward and reverse picks differ (`(1,2)` vs `(0,1)`); see `docs/ADAPTIVE_POLICY_IMPROVEMENT.md`. The 4 MiB result is reproduced exactly by the current simulator (robustness configuration `L2-4MiB`, best fixed 31,680.50 MB).

The forward results are stored in:

`simulator/results/pagerank_50_new_machine/`

The reverse-order results are stored in:

`simulator/results/pagerank_50_reverse_new_machine/`

## 6. Accounting Checks, End-of-Run Flush, and Third-Party L2 Cross-Check

These checks were added to answer "how do we know the simulator's numbers are right?" They do not change any
result: re-running SpMV and BFS reproduced the previous `summary.csv` files exactly.

### 6.1 Accounting checks on every run

`check_accounting()` in `simulator/ctcsim.py` runs on the stats delta of **every kernel run of every policy**,
including the adaptive profiling trials. A failure raises `AccountingError` and stops the run (it is not a Python
`assert`, so `python -O` cannot disable it). The identities are:

| Identity | Meaning |
|---|---|
| accesses = L2 read hits + read misses + write hits + write misses | every access is classified once |
| DRAM-cache lookups = L2 read misses (+ write misses with `--write-fetch`) | every L2 fill reaches the DRAM cache |
| tag lookups (CTC hits + misses) = DRAM-cache lookups + L2 write-backs | every DRAM-cache access looks up its tag |
| tag-probe bytes = 32 B x CTC misses | probes are charged only on CTC misses |
| SCM read bytes = 256 B x DRAM-cache misses | every DRAM-cache miss fetches one line from SCM |
| DRAM data writes = 256 B x DRAM-cache misses + 128 B x write-back hits | fills plus write-back hits |
| dirty-victim DRAM reads = their SCM writes | DRAM-cache victims are read once and written once |
| switch data bytes = 128 B x dirty lines flushed; switch tag bytes = 32 B x dirty tags flushed | switch costs |
| switch SCM writes <= switch data bytes | flushed lines go to the DRAM cache or SCM, never both |
| L2 write-backs <= L2 misses | a write-back needs an eviction, which needs a miss |
| no counter is negative | |

`check_conservation()` also checks, for every policy, that the per-kernel deltas add up exactly to the
state's total change, so no traffic is lost or double counted between kernels, switches, and trials.

Test I in `test_sim.py` confirms that the identities hold on 30 random configurations and that a corrupted counter
(`tag_probe`, `scm_rd`, `dram_data_wr`, `accesses`) is detected.

### 6.2 End-of-run flush

Previously, dirty L2 lines and dirty CTC tag entries still resident after the last iteration were never charged
(a documented limitation). `flush_all()` was added to `ctc_core.cpp` and to the independent
`ref_model.py`. It writes back every dirty L2 data line through the normal write-back path (tag lookup, DRAM-cache
hit -> DRAM write, miss -> SCM write-around) and every dirty CTC entry as one 32 B tag update.

- The flush cost is **always reported** in an `END-OF-RUN FLUSH` section and in the `end_flush_dram_B` and
  `end_flush_scm_B` columns of `summary.csv`. It is measured on a cloned state, so the run itself is unaffected.
- `--final-flush` charges it to the last kernel of the last iteration (it then appears in both windows).
- Tests H (hand-checked) and F (random C++ vs Python cross-check, now with random flushes) cover it.

Measured flush cost as a share of all-iteration DRAM traffic:

| Workload | Flush DRAM traffic, all policies |
|---|---|
| SpMV (model trace, 12 iter.) | 0.007-0.072% |
| Jacobi (model trace, 12 iter.) | <= 0.005% |
| BFS (33 levels) | 0.11-0.20% |

The missing end-of-run flush therefore does not change any policy ranking.

### 6.3 L2 cross-check against pycachesim

`tools/check_l2_pycachesim.py` replays a trace through our simulator with the CTC off (k = 0) and through
**pycachesim 0.3.1**, an independent third-party cache simulator, configured as the same set-associative,
write-back, write-allocate, LRU cache. It compares L2 hits, L2 misses, dirty evictions, and end-of-run flush
write-backs.

```bash
pip install pycachesim
env -u LD_LIBRARY_PATH python3 tools/check_l2_pycachesim.py --trace workloads/spmv/spmv_32768.npz --iters 3
```

Note: pycachesim 0.3.1 does not refresh LRU recency on a store hit (in a 1-set, 2-way cache, `R0 R1 W0 R2` followed
by `R0` misses). Textbook LRU, and our model, refresh it. The script therefore replays each write as load+store:
the load refreshes recency or allocates, and the store marks the line dirty. With read-only streams the two simulators
match without this adjustment.

Results (all EXACT MATCH):

| Trace | L2 | Hits | Misses | Dirty evictions | Flush write-backs |
|---|---|---:|---:|---:|---:|
| SpMV, 3 iter. | 4 MiB, 16-way | 2,907,876 | 103,617 | 206 | 1,980 |
| SpMV, 3 iter. | 4 MiB, 8-way | 2,923,964 | 87,529 | 478 | 1,980 |
| SpMV, 2 iter. | 1 MiB, 16-way | 1,935,502 | 72,160 | 1,877 | 1,195 |
| Jacobi, 4 iter. | 4 MiB, 32-way | 297,036 | 294,724 | 73,539 | 1 |
| Jacobi, 4 iter. | 1 MiB, 16-way | 297,036 | 294,724 | 73,539 | 1 |

Test J in `test_sim.py` repeats the comparison on 60 random small caches (1-8 sets, 8/16/32 ways) and is skipped
if pycachesim is not installed.

### 6.4 Scope of this validation

These checks show that (1) the L2 behaves exactly like an independent LRU cache simulator, (2) every traffic byte
is explained by the events that produce it, and (3) traffic left in the caches at the end of a run is negligible.
They do not validate the CTC and DRAM-cache layers against an external tool (no public simulator models them);
those layers are covered by the hand-checked tests and the independent Python reference model (Test F).

### 6.5 Other fixes in this change

- `test_reporting.py` looked for its traces in `simulator/traces/`, which does not exist; it now uses
  `tests/simulator/basic/` and passes.
- `libctc.so` is now rebuilt whenever `ctc_core.cpp` differs from the source it was built from (recorded in
  `libctc.so.srchash`), so a stale prebuilt library can no longer be loaded. The build is written atomically and
  done once before worker processes start.
