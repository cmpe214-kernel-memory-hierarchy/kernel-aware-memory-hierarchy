# Adaptive Policy Improvement: Same-Window Profiling

Branch: `amina/adaptive-policy-same-window` (built on `amina/sim-invariants-endflush-l2-crosscheck`).

## 1. Problem: trial-order bias in the original policy

`run_ours()` profiles each candidate CTC size (0, 1, 2, 4) on a **different** iteration: candidate `j` runs on
iteration `phase_start + j`, starting from the phase snapshot. On a dynamic workload the iterations differ, so a
candidate's measured traffic depends on which iteration it drew. Reversing the order changes the pairing and the pick.

BFS shows the worst case. Its first levels issue 10, 103, 824 and 2,462 accesses; level 9 issues more than a million.
In forward order, size 0 is profiled on level 0, where every size costs almost nothing, so the policy picks `(0,0)`
and runs the whole BFS with no tag cache: **+18.83%** traffic over best fixed. In reverse order it picks `(4,1)`
(+2.17%).

## 2. Change

`run_ours_v2()` in `simulator/ctcsim.py` adds two variants. The original policy is unchanged and is still reported as
`Ours` (the "before" result).

### Ours-SW: same-window profiling (the proposed policy)

1. **Same iterations for every candidate.** All four sizes are evaluated on the same profiling iterations, each from
   the same cache snapshot. The decision therefore cannot depend on trial order.
2. **Informative window.** The window starts at `--profile-iters` iterations (default 1) and grows one iteration at
   a time, up to `--profile-max` (default 8), until the candidates' costs differ **and** the window has issued at least
   as many accesses as the L2 has lines (32,768 for 4 MiB). A smaller window cannot show eviction behaviour. On BFS this
   makes the window cover levels 0-5 instead of level 0.
3. **Incumbent keeps running.** During profiling, the real cache runs the current pair (the warm-up setting
   `(4,4)` before the first decision), so all reported traffic is real execution.
4. **Switch-cost threshold.** At each decision the policy keeps the incumbent unless the estimated saving over the
   rest of the phase exceeds the estimated one-time switch cost (plus `--switch-margin` x the incumbent's cost; default
   0). This avoids switches that cannot pay for themselves, for example when all candidates tie.

**Important caveat for the report.** The candidates are evaluated as shadow runs on cloned cache states, at no traffic
cost. Real hardware cannot run four full counterfactual caches; the closest mechanism is *set dueling*, which
dedicates a few sampled L2 sets to each candidate and compares them on the same accesses. Ours-SW is therefore an
**idealised upper bound on what profiling-based selection can achieve**, not a cost-accurate hardware design. A
set-sampled version is future work.

### Ours-norm: sequential profiling, normalised (evaluated and rejected)

This variant keeps realistic sequential exploration (each candidate really runs on its own iteration, and that traffic
is counted) but divides each candidate's traffic by its iteration's access count. It does **not** fix the bias: on BFS
it still picks `(0,0)` forward (+18.83%) and `(4,4)` in reverse, and on Jacobi forward and reverse still differ.
Normalising by access count cannot correct for tiny BFS levels that fit in L2 at every size. It is available with
`--policies orig,sw,norm` but is not run by default.

## 3. Results

Steady-state DRAM traffic (iterations 5 to N), relative to best fixed. Baseline configuration: 4 MiB 16-way L2,
DRAM cache 37.5% of the footprint, one decision per run.

| Workload | Best fixed | Oracle | Ours before (fwd / rev) | **Ours-SW (fwd = rev)** |
|---|---|---:|---|---:|
| SpMV (12 it.) | (2,2) 50.84 MB | -75.02%\* | (2,0) +0.15% / (2,0) +0.13% | (2,0) **+0.13%** |
| Jacobi (12 it.) | (2,2) 80.54 MB | +0.00% | (2,1) +0.14% / (1,2) +0.78% | (4,4) **+0.10%** |
| BFS (33 levels) | (2,2) 135.31 MB | -0.01% | (0,0) **+18.83%** / (4,1) +2.17% | (4,4) **+0.32%** |
| PageRank (50 it., 8 MiB) | pending | | | run on desktop (section 5) |

\* SpMV's oracle gain is an L2 capacity-cliff artifact reproduced by the flush-only control
(`docs/ROBUSTNESS_AND_CONTROLS.md`); no tag-cache policy should be expected to reach it.

**BFS with periodic re-profiling** (`--adapt-every 8`), where the best size changes as the frontier grows:

| L2 | Best fixed | Ours before (fwd / rev) | **Ours-SW (fwd = rev)** | Ours-SW picks per phase |
|---|---|---|---:|---|
| 4 MiB | (2,2) 135.31 MB | +8.97% / +4.76% | **+0.15%** | (4,4); (1,1) x 4 |
| 2 MiB | (1,1) 144.30 MB | +9.54% / +7.71% | **+0.65%** | (4,4); (1,1) x 4 |

Results: `simulator/results/policy/bfs_33_adapt8_l2_{4mb,2mb}/`.

### Robustness (17 configurations: DRAM-cache size, write-fetch, L2 size)

From `simulator/results/robustness/robustness_spmv_jacobi_bfs.md`:

| | Ours before | Ours-SW |
|---|---|---|
| Forward and reverse picks agree | 8 of 17 | **17 of 17** |
| Worst result vs best fixed | +18.83% (BFS) | +6.26% (BFS, 2 MiB L2, one decision) |
| BFS, 4 MiB L2, all assumption changes | +18.43% to +18.83% | +0.18% to +0.40% |
| Jacobi, all configurations | up to +0.78% | at most +0.10% |
| SpMV, all configurations | +0.01% to +0.50% | +0.00% to +0.54% |

The one large Ours-SW result (+6.26%, BFS at 2 MiB with a single decision) comes from deciding once on BFS's early
levels, which prefer more CTC ways than the later levels. With re-profiling every 8 levels it drops to +0.65% (table
above).

## 4. Interpretation

- **The improvement is robustness, not a traffic reduction.** Ours-SW removes the trial-order bias (identical picks
  in all 17 configurations) and the large regressions (BFS +18.8% -> +0.3%). It does not beat best fixed on any
  workload, because the oracle shows there is almost nothing to gain from per-kernel sizes on BFS and Jacobi (at most
  0.04%), and SpMV's apparent gain is a flushing artifact.
- **It is close to the oracle where the oracle is meaningful**: within 0.10% on Jacobi and 0.16-0.33% on BFS.
- **Profiling-window choice matters.** Without the informative-window rule, Ours-SW profiled BFS on level 0 only,
  where all sizes tie; the switch-cost threshold then kept `(4,4)` by default. The minimum-access rule makes the
  decision rest on data.

Suggested wording for the report: *"Profiling candidates on different iterations made the adaptive policy
trial-order dependent and caused up to 18.8% extra traffic on BFS. Evaluating all candidates on the same informative
window, with a switch-cost threshold, makes the selection order-independent in all 17 tested configurations and keeps
it within 0.4% of best fixed on BFS at 4 MiB. Because the candidates are evaluated as shadow runs, this is an upper
bound for profiling-based selection; a set-dueling implementation is future work."*

## 5. Running it

The improved policy runs by default alongside the original:

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/bfs/bfs_web_google.npz \
  --iters 33 --jobs 2 --reverse-check --out simulator/results/bfs_33_policy
```

Options: `--policies orig,sw,norm`, `--profile-iters N`, `--profile-max N`, `--switch-margin F`, `--adapt-every N`.
The output prints `Ours-SW picks = [...]; reverse = [...] -> SAME`, and `summary.json` records each decision under
`improved_picks`.

**PageRank** (about 16 GB RAM): the robustness script now also reports Ours-SW, so the desktop run covers both:

```bash
env -u LD_LIBRARY_PATH python3 tools/run_robustness.py --workloads pagerank --jobs 1
```

## 6. Tests and design checks

| Check | How it is guaranteed | Test |
|---|---|---|
| Every candidate starts from an identical cache state | each candidate gets its own clone of the phase snapshot | L |
| Every candidate replays the same profiling iterations | one loop feeds the same iteration to all candidates | L |
| Profiling traffic is not counted as execution | candidates run on clones; reported traffic comes only from the real cache running the incumbent | M (output equals a replay of only the executed sizes) |
| No use of future iterations | the decision uses only the profiling iterations, which the real cache executes before the new pair is applied; the window rule uses only those iterations' sizes | M |
| Profiling window cannot grow forever | capped by `--profile-max` (default 8) and by the phase length | M (tie case) |
| Switch threshold includes dirty data and dirty tags | `est_switch()` charges 128 B per dirty data line when the CTC grows and 32 B per dirty tag entry when it shrinks; per-iteration K1/K2 switches are in the score | - |
| Ties are handled consistently | candidates are ranked by (cost, total CTC ways, k1, k2), independent of trial order; an exact tie with the incumbent keeps the incumbent | L, M |

Forward/reverse agreement of Ours-SW holds **by construction**, so it shows the bias is gone but is not, on its own,
evidence that the policy picks well. The evidence for that is the comparison with best fixed and the oracle in
section 3. Every Ours-SW kernel run also passes the accounting and conservation checks.
