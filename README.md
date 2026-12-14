# Kernel-Aware Dynamic Memory Hierarchy

CMPE 214 project investigating whether GPU cache resources should be partitioned differently for different kernel memory-access patterns.

The project models a GPU memory hierarchy containing:

- L2 cache
- Configurable tag cache (CTC)
- DRAM cache
- Slower backing memory

The simulator compares fixed and adaptive cache-partitioning policies across workloads with different memory-access behaviors.

## Current Project Status

The simulator core has been implemented and validated with hand-checked tests, randomized differential testing at 8, 16, and 32 L2 ways, accounting checks on every run, and an exact L2 match with the third-party simulator pycachesim.

**Final results and the report's numbers are in [`docs/FINAL_RESULTS.md`](docs/FINAL_RESULTS.md).** In short: the
original adaptive policy was trial-order dependent (different picks in 8 of 9 PageRank configurations; up to +18.8%
traffic on BFS); the proposed Ours-SWP policy is order-independent and matches the per-kernel oracle in all 9 PageRank
configurations, reducing DRAM traffic by up to 2.33% relative to the best fixed allocation and never increasing it.
On graph coloring (Shweta's trace) it equals the oracle in 4 of 6 configurations (-5.79% at baseline, where a
flush-only control is +18.4%), the clearest real tag-cache gain. SpMV's large oracle gain is an L2 capacity-cliff
artifact. Two further workloads (connected components, collaborative filtering) tested whether the gain can be predicted
from the access pattern: one prediction failed and one held only weakly.

**Ten workloads are final, five of them with real-GPU traces.** SpMV, Jacobi, ATAX, BFS and SSSP were captured with
NVBit on Google Colab (Tesla T4) and run with the final policies (`docs/NVBIT_RESULTS.md`). On the real-GPU traces,
SSSP shows a per-kernel gain (-0.86% vs best fixed, -29.53% vs the paper's Fixed-4, flush-only control -0.02%);
ATAX and Jacobi show none; BFS loses +15.19% with one early decision and +3.25% with re-profiling every 8 levels; and
SpMV's gain is again a cache-size effect (control -22.71% vs oracle -16.37%). Across all 10 workloads Ours-SWP is never
worse than the paper's 4-way setting. The final presentation is summarized in [Presentation](#presentation).

The simulator currently supports:

- Fixed CTC sizes of 0, 1, 2, and 4 ways
- Best fixed policy
- Per-kernel oracle policy
- Adaptive policy (`Ours`, original) and the improved policies `Ours-SW` and `Ours-SWP` (proposed)
- Flush-only control for the oracle pair
- Reverse trial-order validation
- Periodic adaptive re-profiling
- Configurable L2 capacity
- Configurable L2 associativity using `--l2-ways`
- Real-GPU (NVBit) traces, converted with `tools/nvbit/convert_nvbit_trace.py` and run with `--no-dedupe`
- All-workload figures and tables with `simulator/make_workload_figures.py`

The default L2 configuration remains 4 MiB and 16 ways.

Run the simulator tests with:

```bash
env -u LD_LIBRARY_PATH python3 simulator/test_sim.py
```

Expected result:

```text
RESULT: ALL TESTS PASSED
```

## Workloads

### PageRank

PageRank uses the Web-Google graph in CSR format.

- Vertices: 875,713
- Edges: 5,105,039
- Dangling vertices: 136,259
- Dynamic trace length: 50 iterations
- Kernels: K1 and K2
- Trace file: `workloads/pagerank/pagerank.npz`

### BFS

BFS uses the Web-Google graph and stores one trace for each BFS level.

- Trace file: `workloads/bfs/bfs_web_google.npz`
- Dynamic trace length: 33 levels
- Generator: `workloads/bfs/gen_bfs_trace.py`
- Real-GPU trace: `workloads/bfs/bfs_nvbit.npz` from `bfs.cu` (`workloads/bfs/NVBIT_TRACE.md`)

### Jacobi

Jacobi uses a 2D stencil workload.

- Trace file: `workloads/jacobi/jacobi_768.npz`
- Dynamic trace length: 12 iterations
- Generator: `workloads/jacobi/gen_jacobi_trace.py`
- Real-GPU trace: `workloads/jacobi/jacobi_nvbit.npz` from `jacobi2d.cu` (`workloads/jacobi/NVBIT_TRACE.md`)

### SpMV

SpMV uses a sparse matrix-vector multiplication workload.

- Trace file: `workloads/spmv/spmv_32768.npz`
- Static trace repeated across simulator iterations
- Generator: `workloads/spmv/gen_spmv_trace.py`
- Real-GPU trace: `workloads/spmv/spmv_nvbit.npz` from `spmv_csr.cu` (`workloads/spmv/NVBIT_TRACE.md`)

### Graph coloring (Shweta's trace)

- Trace file: `workloads/coloring/coloring.npz` (re-saved losslessly with `tools/convert_trace.py`)
- Dynamic trace length: 300 iterations in three repeating phases (A, B, C)

### GNN (Shweta's trace)

- Trace file: `workloads/gnn/gnn_cuda.npz` (re-saved losslessly with `tools/convert_trace.py`)
- Dynamic trace length: 48 iterations in four phases of 12

### ATAX (PolyBench)

- y = A^T (A x) on a 2080 x 2080 float matrix; K1 reads rows per thread (uncoalesced), K2 columns (coalesced)
- Trace file: `workloads/atax/atax_2080.npz`; static, 20 iterations
- Generator: `workloads/atax/gen_atax_trace.py`
- Real-GPU trace: `workloads/atax/atax_nvbit20.npz` from `atax.cu` (`workloads/atax/NVBIT_TRACE.md`)

### SSSP (real-GPU trace only)

- Single-source shortest path (Bellman-Ford style) on the Web-Google graph from vertex 0, edge weights 1 + (e mod 7)
- Kernels: `sssp_relax_kernel` (K1) and `sssp_update_kernel` (K2); 12 iterations
- Real-GPU trace: `sssp_nvbit.npz` (337 MB) is too large for GitHub and is kept in the team Google Drive;
  capture steps and results in `workloads/sssp/NVBIT_TRACE.md`

### Connected components

- Label propagation on a Graph500-style R-MAT graph (scale 21: 2,097,152 vertices, 16,429,066 directed edges)
- Static, 12 iterations; the trace is generated, not committed
- Generator: `workloads/cc/gen_cc_trace.py`

### Collaborative filtering

- ALS-style matrix factorisation on a synthetic user-item graph (262,144 users, 8,192 items)
- Static, 12 iterations; the trace is generated, not committed
- Generator: `workloads/cf/gen_cf_trace.py`

### Real-GPU traces (NVBit)

All five were captured on Google Colab (Tesla T4) with NVBit 1.7.6 and the patch
`tools/nvbit/nvbit-1.7.6-simulator.patch`, which records reads/writes and the active mask. For Jacobi and SpMV the
accesses per kernel per iteration equal Shri's earlier RTX 5090 captures exactly (`docs/NVBIT_VALIDATION.md`).

| Workload | Iterations | K1 accesses/iter. | K2 accesses/iter. | Footprint (MiB) | Trace |
|---|---:|---:|---:|---:|---|
| Jacobi 768x768 | 12 | 127,156 | 39,168 | 4.5 | `jacobi_nvbit.npz` (4 MB) |
| SpMV 32,768 x 16 | 12 | 1,001,783 | 3,072 | 4.4 | `spmv_nvbit.npz` (20 MB) |
| ATAX 2080x2080 | 20 | 4,596,865 | 405,665 | 16.5 | `atax_nvbit20.npz` (38 MB) |
| BFS Web-Google | 33 levels | varies by level | varies by level | 27.7 | `bfs_nvbit.npz` (29 MB) |
| SSSP Web-Google | 12 | 13,097,565 | 54,742 | 49.0 | `sssp_nvbit.npz` (337 MB, team Drive) |

Each generator's README (`workloads/<name>/README.md`) states its model and, for connected components and
collaborative filtering, the prediction written before the first run.

## Adaptive Policy

The simulator compares the following policies:

- **Fixed-0, Fixed-1, Fixed-2, Fixed-4**: one CTC size is used for the entire run.
- **Best fixed**: the best result among the fixed policies.
- **Per-kernel oracle**: tries all kernel-size pairs and selects the best pair using measured traffic.
- **Ours**: the original adaptive policy; profiles each candidate CTC size on a different iteration and selects a kernel-specific pair.
- **Ours-SW**: profiles every candidate size on the same informative window from the same cache snapshot, with a switch-cost threshold.
- **Ours-SWP** (proposed): like Ours-SW, but evaluates all 16 (K1,K2) pairs directly, skips the warm-up iteration, and gives each candidate one unscored shadow warm-up iteration before scoring.
- **Flush-only control**: reproduces the oracle pair's L2 way flushes without its extra tag-cache ways.

Details: `docs/ADAPTIVE_POLICY_IMPROVEMENT.md`.

The adaptive policy can also be checked using reverse trial order:

```bash
--reverse-check
```

If the forward and reverse trials select different configurations, the workload is sensitive to profiling trial order.

## Configurable L2 Cache Organization

The simulator supports:

```bash
--l2-mb SIZE
--l2-ways WAYS
```

The number of L2 sets is calculated automatically:

```text
L2 sets = L2 capacity / (L2 ways × L2 line size)
```

For an 8 MiB L2 cache:

| L2 ways | L2 sets |
|---:|---:|
| 8 | 8192 |
| 16 | 4096 |
| 32 | 2048 |

Changing the associativity while keeping capacity fixed allows different cache organizations to be compared fairly.
The associativity must be greater than four so the largest CTC allocation still
leaves at least one L2 data way.

## PageRank Cache-Way Results (historical)

> These numbers use the original adaptive policy. Current cache-way results (all policies) are produced by
> `tools/run_pagerank_cache_matrix.sh` into `simulator/results/cacheway/` and reported in `docs/FINAL_RESULTS.md`.

The PageRank cache-way experiments used an 8 MiB L2 cache and 50 iterations.

| Configuration | Best fixed | Ours forward | Ours reverse | Oracle |
|---|---:|---:|---:|---:|
| 8 ways | 3039.59 MB | 2998.73 MB | 2984.59 MB | 2984.58 MB |
| 16 ways | 2690.22 MB | 2694.88 MB | 2628.43 MB | 2628.34 MB |
| 32 ways | 2246.15 MB | 2244.08 MB | 2246.65 MB | 2243.34 MB |

These are DRAM traffic results from the functional simulator model. They are not direct hardware speedup measurements.

These historical (original-policy) results are stored under:

```text
simulator/results/pagerank_50_8mb_8way/
simulator/results/pagerank_50_8mb_16way/
simulator/results/pagerank_50_8mb_32way/
```

The current results, written by `tools/run_pagerank_cache_matrix.sh`, are under
`simulator/results/cacheway/pagerank_50_8mb_{8,16,32}way/`.

## Final Results: All 10 Workloads

Steady-state DRAM traffic (MB as printed by the simulator, 2^20 bytes). Real-GPU results are used where they exist,
otherwise the model-trace baseline. Pairs are (K1,K2) CTC ways.

| Workload | Trace | Paper Fixed-4 | Best fixed | Oracle | Ours-SWP | SWP vs best fixed | SWP vs paper |
|---|---|---:|---:|---:|---:|---:|---:|
| PageRank | model | 10,886.31 | (0,0) 2,690.22 | (0,1) 2,628.34 | (0,1) 2,628.28 | -2.30% | -75.86% |
| GNN | model | 1,224.47 | (0,0) 913.13 | (1,0) 890.80 | per phase, 892.23 | -2.29% | -27.13% |
| Graph coloring | model | 596.55 | (1,1) 589.89 | (4,1) 555.72 | (4,1) 555.73 | -5.79% | -6.84% |
| Conn. components | model | 20,056.97 | (1,1) 19,600.48 | (1,1) 19,600.48 | (1,1) 19,600.48 | +0.00% | -2.28% |
| Collab. filtering | model | 2,908.54 | (2,2) 2,900.37 | (2,4) 2,897.99 | (2,4) 2,897.99 | -0.08% | -0.36% |
| SpMV (artifact) | NVBit | 51.67 | (0,0) 42.69 | (0,1) 35.71 | (1,4) 39.05 | -8.53% | -24.41% |
| Jacobi | NVBit | 80.55 | (4,4) 80.55 | (4,4) 80.55 | (4,4) 80.55 | +0.00% | +0.00% |
| ATAX | NVBit | 866.33 | (4,4) 866.33 | (4,2) 865.62 | (4,2) 865.62 | -0.08% | -0.08% |
| BFS | NVBit | 543.80 | (0,0) 472.09 | (0,1) 471.87 | per phase, 487.44 | +3.25% | -10.37% |
| SSSP | NVBit | 2,535.26 | (0,0) 1,802.09 | (0,1) 1,786.66 | (0,1) 1,786.66 | -0.86% | -29.53% |

GNN re-profiles every 12 iterations and BFS every 8 levels. PageRank uses an 8 MiB L2, the others 4 MiB. SpMV's
gain is an L2 cache-size effect: the flush-only control saves more than the oracle. Source:
`simulator/results/figures/all_workloads.md`.

To regenerate the table and the three figures (`fig_all_vs_best_fixed`, `fig_all_vs_paper`, `fig_spmv_control`):

```bash
cd simulator && env -u LD_LIBRARY_PATH python3 make_workload_figures.py
```

Per-workload real-GPU details: `docs/NVBIT_RESULTS.md` and `workloads/<name>/NVBIT_TRACE.md`.

## Presentation

The final presentation (CMPE 214, Dec 7, 2026) uses these results. Its results slides:

| Slide | Shows |
|---|---|
| Trial Order Results | the original policy's pick depends on test order (BFS +18.83% vs +2.17%); Ours-SWP gives the same pick in all 56 configurations |
| Per-Kernel Splitting Results | `fig_all_vs_best_fixed`: Ours-SWP vs the best single size, all 10 workloads |
| Paper's 4 Way Setting Comparisons | `fig_all_vs_paper`: traffic saved vs the paper's Fixed-4, never worse on all 10 workloads |
| SpMV Results | `fig_spmv_control`: the flush-only control beats the oracle, so the gain is a cache-size effect |

The slides are in `docs/presentation/CMPE214_Kernel_Aware_Memory_Hierarchy.pdf`.

## Reproducing Experiments

To rerun every experiment in the final report and draw its figures in one step:

```bash
nohup bash tools/run_all_experiments.sh > run_all.log 2>&1 &
```

See "Reproducing the Final Results and Figures" in `docs/EXPERIMENT_GUIDE.md` for the steps, run times and outputs.
This script covers the model-trace experiments. The real-GPU (NVBit) runs are separate: each
`workloads/<name>/NVBIT_TRACE.md` gives the capture steps and the simulator command, and
`simulator/make_workload_figures.py` draws the all-workload figures from the committed results.

General experiment instructions are available in:

```text
docs/EXPERIMENT_GUIDE.md
```

Cache set and associativity experiment details are available in:

```text
docs/CACHE_SET_WAY_EXPERIMENTS.md
```

Simulator validation information is available in:

```text
docs/SIMULATOR_VALIDATION.md
```

The PageRank cache-way matrix can be reproduced with:

```bash
./tools/run_pagerank_cache_matrix.sh
```

To rerun existing configurations:

```bash
FORCE=1 ./tools/run_pagerank_cache_matrix.sh
```

## Repository Structure

```text
.
├── README.md
├── docs/
│   ├── FINAL_RESULTS.md               final numbers for the report (start here)
│   ├── FINAL_REPORT_OUTLINE.md        report structure, figure captions
│   ├── ADAPTIVE_POLICY_IMPROVEMENT.md Ours-SW / Ours-SWP design and results
│   ├── ROBUSTNESS_AND_CONTROLS.md     flush-only control, robustness sweeps
│   ├── SIMULATOR_VALIDATION.md        validation checks
│   ├── SET_DUELING_DESIGN.md          future-work hardware design
│   ├── EXPERIMENT_GUIDE.md
│   ├── CACHE_SET_WAY_EXPERIMENTS.md
│   ├── JACOBI_SPMV_WORKLOADS.md
│   ├── NVBIT_VALIDATION.md
│   ├── NVBIT_RESULTS.md               real-GPU results (ATAX, BFS, SSSP, SpMV, Jacobi)
│   ├── presentation/                  final presentation slides (PDF)
│   └── figures/                       set-dueling design diagram (result figures: simulator/results/figures/)
├── simulator/
│   ├── ctc_core.cpp                   C++ core (built automatically into libctc.so)
│   ├── ctcsim.py                      simulator driver and policies
│   ├── ref_model.py                   Python reference model
│   ├── test_sim.py                    simulator tests
│   ├── test_reporting.py
│   ├── make_workload_figures.py       all-workload figures and table
│   └── results/                       committed results (robustness/, policy/, cacheway/, figures/)
├── tests/
│   ├── simulator/
│   └── workloads/
├── tools/
│   ├── run_all_experiments.sh         reproduce every result and figure
│   ├── run_robustness.py              robustness sweeps per workload
│   ├── run_pagerank_cache_matrix.sh   PageRank cache-way matrix
│   ├── compare_vs_paper.py            Ours-SWP vs the paper's Fixed-4 (54 model-trace rows)
│   ├── make_figures.py                report figures and tables
│   ├── make_design_diagram.py         set-dueling diagram
│   ├── check_l2_pycachesim.py         L2 cross-check against pycachesim
│   ├── convert_trace.py               lossless trace re-save (offsets layout)
│   └── nvbit/                         NVBit patch and trace converter
└── workloads/
    ├── pagerank/  bfs/  jacobi/  spmv/
    ├── coloring/  gnn/                Shweta's traces
    ├── atax/  cc/  cf/                model-trace generators
    └── sssp/                          real-GPU trace only (trace in team Drive)
    (bfs, jacobi, spmv, atax and sssp each have a CUDA program and NVBIT_TRACE.md)
```

## Experiment Output

Each simulator run produces:

```text
summary.csv
summary.json
ours_iterations.csv
traffic.png
```

The terminal output should also be saved as a log file.

All experiment results should be stored under:

```text
simulator/results/
```

The final results are organised as:

```text
simulator/results/robustness/<workload>/<config>/   robustness sweeps (tools/run_robustness.py)
simulator/results/robustness/robustness_<workload>.{csv,md}
simulator/results/policy/                          periodic re-profiling runs
simulator/results/cacheway/                        PageRank cache-way matrix
simulator/results/figures/                         figures and generated report tables
simulator/results/<workload>_nvbit*/               real-GPU (NVBit) runs, e.g. atax_nvbit, bfs_nvbit_adapt8,
                                                   sssp_nvbit_l2_4mb, spmv_nvbit, jacobi_nvbit
```

Use descriptive output names that include:

- Workload name
- Iteration count
- L2 capacity
- L2 associativity

For example:

```text
simulator/results/jacobi_12_8mb_16way/
simulator/results/spmv_50_8mb_16way/
```

## Reproducibility Information

For every experiment, record:

- Workload name
- Input trace
- Input size
- Number of iterations
- L2 capacity
- L2 associativity
- Simulator options
- Best fixed policy
- Adaptive policy
- Oracle policy
- DRAM traffic
- Whether forward and reverse selections match
- Machine memory and CPU information when relevant

## Team and Contributions

CMPE 214 project team: Amina Akhtar, Shweta, Shrivaikunth (Shri). What each person actually did (the original plan is
below for reference).

**Amina**
- PageRank: CUDA implementation, NVBit tracing and the PageRank traces.
- Simulator configuration: aligned the modeled baseline with paper-derived parameters where applicable, and
  documented the remaining simulator-specific assumptions:
  - Paper-derived settings: 128 B L2 line, 16-way 8 MiB baseline L2, LRU replacement, 2 KiB DRAM row buffer,
    32 B CTC line granularity (from the paper's HMS/CTC configuration), direct-mapped DRAM cache with 256 B lines,
    and DRAM-cache capacity equal to 37.5% of the workload footprint (the paper's DRAM cache is one-quarter of SCM).
  - Simulator-specific settings: CTC candidates of 0/1/2/4 ways and one warm-up iteration at k = 4 before measurement.
  - The simulator does not reproduce the paper's complete hardware timing model.
  - The reported PageRank experiments use an 8 MiB L2 through `--l2-mb 8`. The simulator CLI default remains 4 MiB;
    other workloads use 4 MiB unless overridden.
- Simulator validation: found and fixed simulator bugs; hand-traced checks; counter-identity and conservation checks on
  every run; end-of-run flush; exact L2 cross-check against pycachesim; reference-model tests
  (`simulator/test_sim.py`, `docs/SIMULATOR_VALIDATION.md`).
- Controls and robustness: flush-only control, steady-window selection of best fixed and oracle, robustness sweeps
  (DRAM-cache size, write-fetch, L2 size) and cache-way experiments; identified the SpMV gain as an L2 capacity-cliff
  artifact (`docs/ROBUSTNESS_AND_CONTROLS.md`).
- Adaptive policy: diagnosed the original policy's trial-order bias; designed and implemented Ours-SW (same-window
  shadow profiling of each candidate CTC size, scoring K1/K2 combinations, switch-cost threshold) and Ours-SWP
  (same-window shadow profiling of all 16 (K1,K2) pairs, each in its own cache copy, with a shadow warm-up), both with
  periodic re-profiling
  (`docs/ADAPTIVE_POLICY_IMPROVEMENT.md`); set-dueling hardware design as future work (`docs/SET_DUELING_DESIGN.md`).
- Workloads: ATAX, connected-components and collaborative-filtering trace generators; support for
  offset-format traces and the lossless trace converter; integrated Shweta's graph-coloring and GNN traces.
- Final runs on the VM for PageRank, SpMV, graph coloring, GNN, ATAX, connected components and collaborative
  filtering; figures pipeline (`tools/make_figures.py`, including the all-in-one heatmap); results documentation
  (`docs/FINAL_RESULTS.md`), report outline, and review and merging of the team's pull requests.
- Real-GPU traces: wrote the ATAX, BFS and SSSP CUDA programs, captured them with NVBit on Colab (adapted the NVBit
  patch to version 1.7.6), recaptured SpMV and Jacobi so they run with Ours-SWP, and ran all five on the VM,
  including BFS re-profiling and the SSSP 8 MiB L2 check (`docs/NVBIT_RESULTS.md`).
- All-workload figures and table (`simulator/make_workload_figures.py`) and the final presentation slides.

**Shweta**
- Built the initial L2 / CTC / DRAM-cache simulator.
- Added CTC switching cost and warm-up processing.
- Ran the offline (per-kernel) oracle experiment.
- Provided the graph-coloring and GNN traces.

**Shrivaikunth (Shri)**
- Added the Jacobi and SpMV workloads and ran them, including the first NVBit captures on an RTX 5090
  (`docs/JACOBI_SPMV_WORKLOADS.md`).
- Checked the simulator's configuration against the original paper (the settings Amina applied, listed above).
- Ran the SpMV NVBit flush-only control (`simulator/results/spmv_nvbit_control/`), providing evidence consistent with
  the capacity-cliff artifact on the hardware trace.
- Ran the final Jacobi and BFS robustness sweeps and the BFS re-profiling runs.

**Presentation and report**

- Final presentation:
  - Shweta: introduction, background, related work, the base paper vs our idea, and what we measure.
  - Amina: our simulator, the adaptive policy (Ours-SWP), and the live simulation demo (simulator tests,
    pycachesim cross-check, a full simulator run, and the result figures).
  - Shri: trial-order results, per-kernel splitting results, the comparison with the paper's 4-way setting,
    the SpMV control, limitations, and conclusion.
- Final report: written by all three team members.

## Original Project Plan

The original project plan used a five-week schedule (kept for reference; the actual contributions are above).

| Week | Dates | Amina | Shweta | Shrivaikunth |
|---|---|---|---|---|
| 1 | Oct 24–30 | Write PageRank in CUDA and test NVBit | Build the L2/CTC/DRAM-cache simulator | Create hand-checked test traces and record configuration settings |
| 2 | Oct 31–Nov 6 | Collect PageRank traces | Add CTC switching cost and warm-up processing | Check expected simulator results |
| 3 | Nov 7–13 | Run fixed CTC experiments | Run the offline oracle experiment | Generate result graphs |
| 4 | Nov 14–20 | Add the dynamic policy | Fix simulator bugs and connect the policy | Run all policies and reverse-order tests |
| 5 | Nov 21–30 | Report, cleanup, and slides | Report, cleanup, and slides | Report, cleanup, and slides |
