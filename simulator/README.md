# ctcsim: kernel-aware L2/CTC partitioning simulator

Functional traffic model (bytes only, no timing) for: L2 + Configurable Tag Cache (CTC) +
DRAM-cache tags + SCM. Compares Fixed-0/1/2/4, Best fixed, Per-kernel oracle, and Ours.
The driver supports both repeating static traffic and changing per-iteration traffic.

## Files
| File | Purpose |
|---|---|
| `ctc_core.cpp` | Fast C++ core (cache models, way flushing on CTC-size change) |
| `ctcsim.py` | Driver: policies, warm-up, trial/pick logic, oracle, reports, plot |
| `ref_model.py` | Slow independent Python model, used only to cross-check the core |
| `test_sim.py` | Hand-checked tests + 40 random cross-checks. **Run first.** |
| `gen_pagerank_trace.py` | Builds K1/K2 traces from a graph (backup plan if NVBit fails) |

## Run (use the SYSTEM compiler, not GCC 4.5.1; Python needs a clean library path)
```bash
cd ctcsim
env -u LD_LIBRARY_PATH python3 test_sim.py            # must end with: ALL TESTS PASSED
env -u LD_LIBRARY_PATH python3 gen_pagerank_trace.py --edges web-Google.txt --out traces/pagerank.npz
env -u LD_LIBRARY_PATH python3 ctcsim.py --trace traces/pagerank.npz --iters 50 --jobs 4 --reverse-check --out results
# Dynamic trace: re-profile Ours every 10 iterations
env -u LD_LIBRARY_PATH python3 ctcsim.py --trace traces/dynamic.npz --iters 50 --adapt-every 10 --jobs 4 --reverse-check --out results_dynamic
```
`libctc.so` is compiled automatically on first run with `/usr/bin/g++ -std=c++11`.
Needs: python3, numpy (matplotlib optional, for `traffic.png`).

## Trace format
`.npz` with `k1_addr`, `k1_wr`, `k2_addr`, `k2_wr`: one entry per warp-level memory access at
128 B line granularity (byte addresses, `wr` = 0 read / 1 write), in execution order, one iteration
of each kernel. This static format is replayed every iteration. For changing traffic, each of the four
fields is a one-dimensional object array, with one object per iteration; each object contains that
iteration's variable-length address or read/write array:

```python
np.savez("traces/dynamic.npz",
    k1_addr=np.array([k1_addr_0, k1_addr_1], dtype=object),
    k1_wr=np.array([k1_wr_0, k1_wr_1], dtype=object),
    k2_addr=np.array([k2_addr_0, k2_addr_1], dtype=object),
    k2_wr=np.array([k2_wr_0, k2_wr_1], dtype=object))
```

Use `--adapt-every N` to repeat Ours' four-size profiling trial every N iterations. It can then
select a different `(k1,k2)` pair for each traffic phase. `--adapt-every 0` preserves the original
one-time selection. For NVBit output, convert each warp instruction to distinct 128 B lines. Text
traces (`R 0x...` / `W 12345`, one per line) load via `parse_text_trace()`.

## Model (exactly what is counted)
* **L2**: 4 MiB default, 16 ways, 128 B lines, LRU, write-back. Write miss = write-validate (no fetch)
  unless `--write-fetch`.
* **CTC size k**: data uses ways 0..15-k; CTC uses k ways. Each CTC way holds 1/16 of all tag entries
  (one entry = one 2 KiB DRAM row = 8 tags = 32 B), set-associative, LRU. k=0 means every tag lookup probes DRAM.
* **Tag lookup** happens on every L2 read miss and every dirty L2 eviction. CTC hit = free. Miss = one 32 B tag
  probe. A tag change (fill, or dirty bit going 0->1 with `dirty_in_tag`) dirties the CTC entry; a dirty entry evicted
  from the CTC costs a 32 B tag update. With k=0 a tag change is a 32 B DRAM write.
* **DRAM cache**: direct-mapped, 256 B lines (two L2 lines), tags only, size = 37.5 % of the trace footprint.
  Hit = 128 B DRAM read. Miss = 256 B SCM read + 256 B DRAM fill; dirty halves of the victim are read from DRAM and
  written to SCM. A dirty L2 eviction that hits writes 128 B to DRAM; a miss is written around to SCM (128 B).
* **Switch (k changes)**: ways that change owner are flushed. Dirty data line = 128 B, dirty tag entry = 32 B, clean
  dropped. Counted in the **switch** bucket, never in a kernel's traffic. Assumptions: no extra tag probe is charged for
  a switch write-back, and lines flushed from L2 that miss in the DRAM cache go to SCM (`switch_scm_wr`).
* **Warm-up**: one iteration at k=4, excluded from all results; every policy starts from a clone of that state, so
  the transition into its first size is charged as a switch.
* **Ours**: iterations 1-4 run each size (0,1,2,4) for both kernels; record T1, T2 (DRAM bytes without switch) and the dirty
  profile at the end of each kernel; score every (k1,k2) as T1(k1)+T2(k2)+S(K1->K2)+S(K2->K1); use the best pair.
  With `--adapt-every N`, the profiling process is repeated at every phase boundary, allowing the
  selected pair to change as traffic changes. Real switch write-backs are still counted.
* **Windows reported**: `all` = every iteration (Ours includes its 4 trial iterations); `steady` = iterations 5..N for every policy.
* **Time proxy** = (DRAM + SCM bytes) / `--bw-gbps` (default 320). Rough; not a runtime prediction.

## Reading the output
`summary.csv/json` (both windows, every traffic component), `ours_iterations.csv` (k per kernel per iteration),
`traffic.png`. `--reverse-check` runs the trials in order 4,2,1,0; if the pick differs from the forward pick,
trial order is biasing the result (the proposal's "trial order could bias the pick" risk). Check it on your real trace.

## Limitations
No timing, no bypass policy, no exact CTC sector layout (k ways = k/16 of all tags is the proposal's simplification),
one L2 slice (no per-partition split). Dirty lines still resident at the end of a run are not charged by default;
their size is always reported ("END-OF-RUN FLUSH" section), and `--final-flush` charges them to the last iteration.

## Improved adaptive policy (Ours-SW)
`run_ours_v2()` evaluates every candidate size on the same informative profiling window from the same snapshot (shadow
runs; the real cache keeps the incumbent pair), then applies a switch-cost threshold. It is reported as `Ours-SW` next
to the original `Ours`. Options: `--policies orig,sw,norm`, `--profile-iters`, `--profile-max`, `--switch-margin`.
See `docs/ADAPTIVE_POLICY_IMPROVEMENT.md`.

## Controls and selection
* **Flush-only control**: when the oracle picks different sizes for K1 and K2, a control row runs both kernels at
  `min(k1,k2)` with the oracle's L2 data-way flushes but no extra CTC ways (`--no-flush-control` skips it). If it
  matches the oracle, the oracle's gain comes from flushing, not tag caching. See `docs/ROBUSTNESS_AND_CONTROLS.md`.
* **Selection window**: Best fixed and the oracle are picked on the steady window, the one Ours is compared on
  (`--select-window all` restores the old all-iterations selection).
* `libctc.so` is built automatically and is not tracked by git.

## Built-in checks
Every kernel run is checked against counter identities (`check_accounting`) and every policy run against
conservation (`check_conservation`); a failure stops the run with `AccountingError`. The L2 can be checked
against the third-party simulator pycachesim with `tools/check_l2_pycachesim.py` (see `docs/SIMULATOR_VALIDATION.md`).
