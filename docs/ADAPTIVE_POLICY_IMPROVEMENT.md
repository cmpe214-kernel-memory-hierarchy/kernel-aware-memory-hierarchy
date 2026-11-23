# Adaptive Policy Improvement: Same-Window Profiling (Ours-SW and Ours-SWP)

## 1. Problem: trial-order bias in the original policy

`run_ours()` profiles each candidate CTC size (0, 1, 2, 4) on a **different** iteration: candidate `j` runs on
iteration `phase_start + j`, starting from the phase snapshot. On a dynamic workload the iterations differ, so a
candidate's measured traffic depends on which iteration it drew. Reversing the order changes the pairing and the pick.

BFS shows the worst case. Its first levels issue 10, 103, 824 and 2,462 accesses; level 9 issues more than a million.
In forward order, size 0 is profiled on level 0, where every size costs almost nothing, so the policy picks `(0,0)`
and runs the whole BFS with no tag cache: **+18.83%** traffic over best fixed. In reverse order it picks `(4,1)`
(+2.17%). On PageRank the original policy picks `(1,2)` forward (+0.17%) but `(0,1)` in reverse (-2.30%, the oracle):
the gain exists, but the policy only finds it by luck of ordering.

## 2. Changes

`run_ours_v2()` in `simulator/ctcsim.py` adds the improved variants. The original policy is unchanged and is still
reported as `Ours` (the "before" result). By default every run reports `Ours`, `Ours-SW` and `Ours-SWP`, each in
forward and reverse candidate order.

### Ours-SW: same-window profiling, per size

1. **Same iterations for every candidate.** All four sizes are evaluated on the same profiling iterations, each from
   the same cache snapshot, so the decision cannot depend on trial order.
2. **Informative window.** The window grows one iteration at a time, up to `--profile-max` (default 8), until the
   candidates' costs differ **and** the window has issued at least as many accesses as the L2 has lines. On BFS this
   makes the window cover levels 0-5 instead of level 0.
3. **Incumbent keeps running.** During profiling the real cache runs the current pair (the warm-up setting `(4,4)`
   before the first decision), so all reported traffic is real execution.
4. **Switch-cost threshold.** The policy keeps the incumbent unless the estimated saving over the rest of the phase
   exceeds the estimated one-time switch cost (128 B per dirty data line when the CTC grows, 32 B per dirty tag entry
   when it shrinks), plus `--switch-margin` x the incumbent's cost (default 0).

Ours-SW measures each size with both kernels at that size and then combines per-kernel costs into pair scores.

### Ours-SWP: same-window profiling, pair-aware, warm-up skipped (the proposed policy)

Ours-SW misses PageRank's per-kernel gain for two reasons, and Ours-SWP fixes both:

1. **Pairs are measured, not estimated.** All 16 `(k1,k2)` pairs are run directly on the same window from the same
   snapshot, each kernel at its own size. The score therefore includes how one kernel's CTC size changes the cache
   state the other kernel sees, plus the real kernel-boundary switch traffic. Ours-SW's per-size runs cannot see this
   interaction.
2. **Warm-up skip.** Iteration 0 replays the same trace used to warm the caches, so it is not representative. Before
   the first decision the real cache runs one iteration (`--skip-warmup`, default 1) with the incumbent, and profiling
   starts at iteration 1.

3. **Shadow warm-up (added November 22).** Each candidate pair's shadow copy first runs one unscored iteration
   (`--shadow-warm`, default 1), then the scored window starts. Without it the score covered only one K1-then-K2
   pass, so the cost that K2's allocation imposes on the *next* K1 was never measured: on PageRank with an 8-way L2,
   Ours-SWP picked `(0,4)` in every phase (+0.82% vs best fixed) while the oracle is `(0,1)` (-1.81%). The one-time
   transition from the incumbent now also falls in the unscored iteration.

The informative-window rule, the incumbent rule and the switch-cost threshold are the same as for Ours-SW.

> **Results below were produced before the shadow warm-up** and are being regenerated one workload at a time (see the
> status table in `docs/FINAL_RESULTS.md`). Preliminary checks with the shadow warm-up: Jacobi and BFS (single
> decision) are unchanged except Jacobi baseline `(4,4)` +0.10%; SpMV now picks `(1,4)` at -62% to -67% because the
> longer measurement exposes the L2 capacity-cliff effect (the flush-only control reproduces it, so this is not a
> tag-cache benefit; at 2 MiB L2 Ours-SWP equals best fixed); BFS with re-profiling at 2 MiB L2 is +1.49% (was +0.65%),
> because each profiling window now keeps the incumbent for one more iteration.

### Caveat: an idealised upper bound

The candidates are evaluated as shadow runs on cloned cache states, at no traffic cost. Real hardware cannot run 4
(Ours-SW) or 16 (Ours-SWP) full counterfactual caches. The closest mechanism is *set dueling*, which dedicates a few
sampled L2 sets to each candidate and compares them on the same accesses. Ours-SW and Ours-SWP are therefore
**idealised upper bounds on what profiling-based selection can achieve**, not cost-accurate hardware designs. A
set-dueling version is designed in `docs/SET_DUELING_DESIGN.md` as future work.

### Ours-norm (evaluated and rejected)

Sequential profiling as in the original policy, but with each candidate's traffic divided by its iteration's access
count. It does not fix the bias (BFS still picks `(0,0)` forward, +18.83%) and is off by default
(`--policies orig,sw,pair,norm` enables it).

## 3. Results

Steady-state DRAM traffic (iterations 5 to N), relative to best fixed; one decision per run. Forward and reverse picks
of Ours-SW and Ours-SWP are identical in every run, so one number is shown.

### 3.1 Baseline configuration, all workloads

4 MiB 16-way L2 (8 MiB for PageRank), DRAM cache 37.5% of the footprint.

| Workload | Best fixed | Oracle | Ours before (fwd / rev) | Ours-SW | **Ours-SWP** |
|---|---|---:|---|---:|---:|
| PageRank (50 it.) | (0,0) 2690.22 MB | (0,1) -2.30% | (1,2) +0.17% / (0,1) -2.30% | (1,2) +0.20% | **(0,4) -1.57%** |
| SpMV (12 it.) | (2,2) 50.84 MB | (0,2) -75.02%\* | (2,0) +0.15% / (2,0) +0.13% | (2,0) +0.13% | **(2,2) +0.00%** |
| Jacobi (12 it.) | (2,2) 80.54 MB | (2,2) +0.00% | (2,1) +0.14% / (1,2) +0.78% | (4,4) +0.10% | **(2,2) +0.00%** |
| BFS (33 levels) | (2,2) 135.31 MB | (2,4) -0.01% | (0,0) +18.83% / (4,1) +2.17% | (4,4) +0.32% | **(4,4) +0.32%** |

\* SpMV's oracle gain is an L2 capacity-cliff artifact reproduced by the flush-only control
(`docs/ROBUSTNESS_AND_CONTROLS.md`); no tag-cache policy should be expected to reach it.

**PageRank is the one workload with a real per-kernel opportunity.** The flush-only control does not reproduce the
oracle's gain (+0.27% vs -2.30%): K1 prefers no CTC ways (2369 MB at k=0 vs 2439 MB at k=1), while K2 prefers some
(321 MB at k=0, 258 MB at k=1). Ours-SWP captures 68% of the oracle's gain in the baseline.

### 3.2 PageRank robustness (6 configurations)

From `simulator/results/robustness/robustness_pagerank.md`:

| Config | Best fixed | Oracle | Ours before (fwd / rev) | Ours-SW | **Ours-SWP** | Flush control |
|---|---|---:|---|---:|---:|---:|
| baseline (8 MiB) | (0,0) | -2.30% | +0.17% / -2.30% | +0.20% | **-1.57%** | +0.27% |
| DRAM cache 25% | (0,0) | -2.19% | +2.31% / -1.43% | +2.30% | **-1.44%** | +0.28% |
| DRAM cache 50% | (0,0) | -2.33% | +1.99% / -2.27% | +1.98% | **-1.47%** | +0.46% |
| write-fetch | (1,1) | -0.49% | -0.04% / -0.48% | -0.02% | **-0.45%** | +3.05% |
| L2 4 MiB | (0,0) | -0.23% | -0.22% / -0.22% | -0.22% | **-0.23%** | +0.00% |
| L2 16 MiB | (1,1) | +0.00% | +0.13% / +0.84% | +0.00% | **+3.71%** | - |

Ours-SWP beats best fixed in 5 of 6 configurations, capturing 63-100% of the oracle's gain. The exception is the
16 MiB L2 (section 5).

### 3.3 Robustness summary, all workloads (23 configurations)

PageRank's 6 configurations plus the 17 of `simulator/results/robustness/robustness_spmv_jacobi_bfs.md`
(DRAM-cache size, write-fetch, L2 size):

| | Ours before (fwd / rev) | Ours-SW | **Ours-SWP** |
|---|---|---|---|
| Forward and reverse picks agree | 9 of 23 | 23 of 23 | **23 of 23** |
| Better than best fixed | 2 / 7 of 23 | 2 of 23 | **6 of 23** (PageRank x5, SpMV write-fetch) |
| Within 0.5% of best fixed or better | 15 / 15 of 23 | 18 of 23 | **20 of 23** |
| Worst result vs best fixed | +18.83% / +7.83% (BFS) | +6.26% (BFS, 2 MiB) | +6.26% (BFS, 2 MiB) |

The original policy's reverse order beats best fixed in 7 configurations only because reverse order happens to
profile the right sizes on the right iterations; in forward order it does so in 2.

The three Ours-SWP results above +0.5% are BFS at 2 MiB (+6.26%) and 8 MiB (+1.84%) L2, and PageRank at 16 MiB L2
(+3.71%). All three come from a single early decision on a workload whose behaviour changes later (section 4).

## 4. Periodic re-profiling (BFS)

BFS's frontier grows from a few vertices to most of the graph, so the best size changes during the run. With
`--adapt-every 8` the improved policies re-profile every 8 levels:

| L2 | Best fixed | Ours before (fwd / rev) | Ours-SW | **Ours-SWP** | Ours-SWP picks per phase |
|---|---|---|---:|---:|---|
| 2 MiB | (1,1) 144.30 MB | +9.54% / +7.71% | +0.65% | **+0.65%** | (4,4); (1,1) x 4 |
| 4 MiB | (2,2) 135.31 MB | +8.97% / +4.76% | +0.15% | **+0.15%** | (4,4); (1,2); (1,2); (2,2); (1,1) |
| 8 MiB | (1,1) 128.20 MB | +7.83% / +6.13% | +0.06% | **+0.06%** | (4,4); (1,1) x 4 |

Re-profiling brings BFS within 0.65% of best fixed at every L2 size. Results:
`simulator/results/policy/bfs_33_adapt8_l2_{2mb,4mb,8mb}/`.

## 5. Limitations

- **Idealised evaluation.** Shadow runs on cloned caches are free; a hardware version (set dueling) would measure
  fewer sets and add noise. The results are an upper bound for profiling-based selection.
- **One early decision can be wrong when behaviour changes later.** With a 16 MiB L2, PageRank's working set nearly
  fits, so the first profiled iteration (still filling the larger cache) favours `(2,1)` while the steady state favours
  `(1,1)`: +3.71%. BFS at 2 MiB and 8 MiB L2 shows the same effect (+6.26%, +1.84%), and periodic re-profiling fixes
  it there (section 4). PageRank at 16 MiB with re-profiling has not been run yet:

  ```bash
  env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/pagerank/pagerank.npz --iters 50 \
    --l2-mb 16 --adapt-every 10 --jobs 1 --reverse-check --out simulator/results/policy/pagerank_l2_16mb_adapt10
  ```
- **Limited opportunity.** On BFS and Jacobi the oracle is at most 0.04% better than best fixed, so no per-kernel
  policy can do much there; Ours-SWP's job on those workloads is to avoid losses, which it does at 4 MiB.

## 6. Interpretation and suggested wording

- **The original policy was unreliable**: its pick depended on trial order in 14 of 23 configurations, and it lost
  up to 18.8% on BFS.
- **Same-window profiling removes the order dependence** (23 of 23), and **pair-aware profiling with the warm-up
  skip finds the real per-kernel gain on PageRank** (-1.57% in the baseline, 63-100% of the oracle's gain in 5 of 6
  configurations), while matching best fixed on SpMV and Jacobi.

Suggested wording for the report: *"Profiling candidates on different iterations made the adaptive policy
trial-order dependent and caused up to 18.8% extra traffic on BFS. Evaluating all (K1,K2) pairs on the same
informative window, after skipping the warm-up iteration and with a switch-cost threshold, makes the selection
order-independent in all 23 tested configurations and reduces PageRank's DRAM traffic by 1.57% relative to the best
fixed allocation (oracle: 2.30%). When workload behaviour changes after the first decision, periodic re-profiling is
needed (BFS within 0.65% of best fixed). Because candidates are evaluated as shadow runs, these results are an upper
bound for profiling-based selection; a set-dueling implementation is future work."*

## 7. Running it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/bfs/bfs_web_google.npz \
  --iters 33 --jobs 2 --reverse-check --out simulator/results/bfs_33_policy
```

Options: `--policies orig,sw,pair,norm`, `--profile-iters N`, `--profile-max N`, `--skip-warmup N`,
`--switch-margin F`, `--adapt-every N`. The output prints `Ours-SWP picks = [...]; reverse = [...] -> SAME`, and
`summary.json` records each decision under `improved_picks`. `tools/run_robustness.py` reports `sw_*` and `swp_*`
columns.

## 8. Tests and design checks

| Check | How it is guaranteed | Test |
|---|---|---|
| Every candidate starts from an identical cache state | each candidate gets its own clone of the phase snapshot | L, N |
| Every candidate replays the same profiling iterations | one loop feeds the same iteration to all candidates | L, N |
| Profiling traffic is not counted as execution | candidates run on clones; reported traffic comes only from the real cache running the incumbent | M, N (output equals a replay of only the executed sizes) |
| No use of future iterations | the decision uses only the profiling iterations, which the real cache executes before the new pair is applied | M, N |
| Profiling window cannot grow forever | capped by `--profile-max` (default 8) and by the phase length | M (tie case) |
| Warm-up iteration is not profiled (Ours-SWP) | the first window starts after `--skip-warmup` iterations run with the incumbent | N |
| Switch threshold includes dirty data and dirty tags | `est_switch()` charges 128 B per dirty data line and 32 B per dirty tag entry; Ours-SWP's pair scores also include measured per-iteration switch traffic | - |
| Ties are handled consistently | ranked by (cost, total CTC ways, k1, k2), independent of trial order; an exact tie with the incumbent keeps the incumbent | L, M, N |

Forward/reverse agreement holds **by construction**, so it shows the order bias is gone but is not, on its own,
evidence that the policy picks well. The evidence for that is the comparison with best fixed and the oracle in
section 3. Every kernel run of every policy also passes the accounting and conservation checks.
