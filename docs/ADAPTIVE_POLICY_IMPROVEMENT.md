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

### Ours-SWP: same-window profiling, pair-aware, with warm-ups (the proposed policy)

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

Results in section 3 use the shadow warm-up. All four workloads are final (status table in `docs/FINAL_RESULTS.md`).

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

Steady-state DRAM traffic relative to best fixed. Full tables: `docs/FINAL_RESULTS.md` section 3.

### 3.1 PageRank (final, 9 configurations)

| Config | Oracle | Ours fwd / rev | Ours-SW | **Ours-SWP** |
|---|---:|---|---:|---:|
| baseline (8 MiB, 16-way) | -2.30% | +0.17% / -2.30% | +0.20% | **-2.30%** |
| DRAM cache 25% | -2.19% | +2.31% / -1.43% | +2.30% | **-2.18%** |
| DRAM cache 50% | -2.33% | +1.99% / -2.27% | +1.98% | **-2.33%** |
| write-fetch | -0.49% | -0.04% / -0.48% | -0.02% | **-0.49%** |
| L2 4 MiB | -0.23% | -0.22% / -0.22% | -0.22% | **-0.23%** |
| L2 16 MiB | +0.00% | +0.13% / +0.84% | +0.00% | **+0.00%** |
| 8 MiB, 8-way | -1.81% | -1.34% / -1.81% | -1.81% | **-1.81%** |
| 8 MiB, 32-way | -0.12% | -0.09% / +0.02% | +0.00% | **-0.12%** |

(The 8 MiB 16-way cache-way run is the baseline row.) Ours-SWP picks the same pair in forward and reverse order in
all 9 configurations and is within 0.01 percentage points of the oracle in all 9. Ours-SW, which estimates mixed
pairs from same-size runs, misses the oracle in 6 of 9 and regresses by up to +2.30%. The original policy reaches the
oracle mainly in reverse order, by luck of which iteration each candidate is profiled on.

**Effect of the shadow warm-up on PageRank:**

| Config | Oracle | Ours-SWP without | **Ours-SWP with** |
|---|---|---:|---:|
| 8 MiB, 8-way | (0,1) -1.81% | (0,4) +0.82% | **(0,1) -1.81%** |
| 8 MiB, 16-way | (0,1) -2.30% | (0,4) -1.57% | **(0,1) -2.30%** |
| DRAM cache 25% | -2.19% | -1.44% | **-2.18%** |
| DRAM cache 50% | -2.33% | -1.47% | **-2.33%** |
| L2 16 MiB | (1,1) +0.00% | (2,1) +3.71% | **(1,1) +0.00%** |

Without the warm-up, the score covered one K1-then-K2 pass, so a pair that gives K2 many CTC ways looked cheap: the
data K2 evicts is needed by the *next* K1, outside the window. With the warm-up the scored iteration includes that
cost. (The 16 MiB regression was first attributed to a single early decision; re-running showed the short window was
the cause.)

**Re-profiling** (`--adapt-every 10`) is not needed for PageRank: Ours-SWP picks the oracle pair in every phase at
8 ways and at 16 MiB. The original policy loses 4-90% with re-profiling because each re-profile runs real trial
iterations at every size.

### 3.2 SpMV (final, 6 configurations)

Full table in `docs/FINAL_RESULTS.md` section 3.2. Ours-SWP is order-independent in all 6 configurations and gives
-62% to -67% where the oracle gives -75% to -78%, and 0.00% at 2 MiB L2. The flush-only control beats the oracle in
every configuration with a gain (also on the NVBit trace: -19.89% vs -19.87%), so this is the L2 capacity-cliff
artifact (`docs/ROBUSTNESS_AND_CONTROLS.md`), not a tag-cache benefit. Ours and Ours-SW stay within +0.54% of best fixed.

### 3.3 Jacobi and BFS (final)

Full tables in `docs/FINAL_RESULTS.md` sections 3.3 and 3.4. Baseline configuration:

| Workload | Oracle | Ours fwd / rev | Ours-SW | Ours-SWP | Ours-SWP fwd = rev |
|---|---:|---|---:|---:|---|
| Jacobi | +0.00% | +0.14% / +0.78% | +0.10% | +0.10% | 5 of 5 configurations |
| BFS | -0.01% | +18.83% / +2.17% | +0.32% | +0.32% | 6 of 6 configurations |

The original policy's forward and reverse picks differ in 3 of 5 Jacobi and 6 of 6 BFS configurations. BFS's
frontier grows from a few vertices to most of the graph, so one early decision can be wrong: Ours-SWP is +6.26% at
2 MiB and +1.84% at 8 MiB L2. Re-profiling every 8 levels reduces these to +1.49% and +1.01% (4 MiB: +0.31%).

### 3.4 Graph coloring and GNN (final; Shweta's traces)

Full tables in `docs/FINAL_RESULTS.md` sections 3.5 and 3.6. Baseline configuration, 4 MiB L2:

| Workload | Oracle | Flush-only control | Ours fwd / rev | Ours-SW | Ours-SWP | Ours-SWP, re-profiling |
|---|---:|---:|---|---:|---:|---:|
| Graph coloring | -5.79% | +18.41% | +11.72% / +1.13% | +3.26% | **-5.79%** | -5.87% (every 30) |
| GNN | -2.45% | +0.30% | -2.41% / -2.45% | -2.45% | +0.00% | **-2.29%** (every 12) |

Both have a real per-kernel opportunity (the control does not reproduce it). On graph coloring Ours-SWP equals the
oracle in 4 of 6 configurations while the original policy's picks depend on order in all 6. On GNN one decision in the
first phase (where K1 is short) keeps (0,0); re-profiling at each phase picks (1,0) in phases 1-2 and recovers the gain. Ours-SWP is order-independent in all 12
configurations.

### 3.5 ATAX (final; PolyBench model trace)

Full table in `docs/FINAL_RESULTS.md` section 3.7. The uncoalesced K1 and coalesced K2 prefer different allocations
((0,1) in most configurations), but because both stream a matrix larger than the DRAM cache the gain is small (-0.04%
to -0.50%). Every policy, including the original one, finds the oracle pair in all 6 configurations: the iterations are
identical, so there is no trial-order bias to expose.

### 3.6 Connected components and collaborative filtering (final; model traces)

Two workloads chosen to test whether the gain can be predicted (`docs/FINAL_RESULTS.md` section 3.8). Connected
components has no per-kernel opportunity (oracle at most -0.01%: K2 is 0.8% of the accesses); collaborative filtering
leans the predicted way (K1 fewer ways than K2 in 5 of 6 configurations) but gains at most 0.44%. Every policy,
including the original one, picks the oracle pair in both orders in all 12 configurations.

## 4. Limitations

- **Idealised evaluation.** Shadow runs on cloned caches are free; a hardware version (set dueling,
  `docs/SET_DUELING_DESIGN.md`) would measure fewer sets, add noise and pay for leader sets running poor pairs.
- **Cost of profiling windows.** The warm-ups make each profiling window at least two iterations, during which the
  real cache keeps the incumbent pair; with frequent re-profiling on short phases (BFS) this costs traffic.
- **Limited opportunity.** On BFS and Jacobi the oracle is at most 0.04% better than best fixed, so no per-kernel
  policy can gain there; SpMV's apparent gain is the capacity-cliff artifact.
- **Early, near-tied windows.** If the first phase cannot tell candidates apart (GNN) or hides a later footprint
  (GNN at 8 MiB L2, where any CTC way pushes the footprint out of L2), one decision can miss or regress; phase-aligned
  re-profiling recovers most of it, and a guard for near-zero L2 misses would avoid the 8 MiB case.

## 5. Interpretation and suggested wording

Suggested wording for the report: *"Profiling candidates on different iterations made the original adaptive policy
trial-order dependent: on PageRank, forward and reverse candidate order chose different allocations in 8 of 9
configurations. Evaluating every (K1,K2) pair on the same profiling window from the same cache snapshot, with one
unscored warm-up iteration per candidate, makes the selection order-independent and finds the best per-kernel
allocation in all 9 PageRank configurations, reducing DRAM traffic by up to 2.33% relative to the best fixed
allocation and never increasing it. Because candidates are evaluated as shadow runs, this is an upper bound for
profiling-based selection; a set-dueling implementation is future work."*

## 6. Running it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/bfs/bfs_web_google.npz \
  --iters 33 --jobs 2 --reverse-check --out simulator/results/bfs_33_policy
```

Options: `--policies orig,sw,pair,norm`, `--profile-iters N`, `--profile-max N`, `--skip-warmup N`,
`--switch-margin F`, `--adapt-every N`, `--shadow-warm N`. The output prints `Ours-SWP picks = [...]; reverse = [...] -> SAME`, and
`summary.json` records each decision under `improved_picks`. `tools/run_robustness.py` reports `sw_*` and `swp_*`
columns.

## 7. Tests and design checks

| Check | How it is guaranteed | Test |
|---|---|---|
| Every candidate starts from an identical cache state | each candidate gets its own clone of the phase snapshot | L, N |
| Every candidate replays the same profiling iterations | one loop feeds the same iteration to all candidates | L, N |
| Profiling traffic is not counted as execution | candidates run on clones; reported traffic comes only from the real cache running the incumbent | M, N (output equals a replay of only the executed sizes) |
| No use of future iterations | the decision uses only the profiling iterations, which the real cache executes before the new pair is applied | M, N |
| Profiling window cannot grow forever | capped by `--profile-max` (default 8) and by the phase length | M (tie case) |
| Warm-up iteration is not profiled (Ours-SWP) | the first window starts after `--skip-warmup` iterations run with the incumbent | N |
| Shadow warm-up is not scored (Ours-SWP) | each candidate's copy runs `--shadow-warm` iterations before its scored window; the real cache runs the incumbent throughout | N (replay test: output equals the executed sizes) |
| Switch threshold includes dirty data and dirty tags | `est_switch()` charges 128 B per dirty data line and 32 B per dirty tag entry; Ours-SWP's pair scores also include measured per-iteration switch traffic | - |
| Ties are handled consistently | ranked by (cost, total CTC ways, k1, k2), independent of trial order; an exact tie with the incumbent keeps the incumbent | L, M, N |

Forward/reverse agreement holds **by construction**, so it shows the order bias is gone but is not, on its own,
evidence that the policy picks well. The evidence for that is the comparison with best fixed and the oracle in
section 3. Every kernel run of every policy also passes the accounting and conservation checks.
