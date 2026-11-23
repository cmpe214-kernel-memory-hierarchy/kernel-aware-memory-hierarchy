# Kernel-Aware Dynamic Memory Hierarchy

## 1. Abstract

Briefly describe the project goal, simulator, adaptive policy, workloads, and main findings.

## 2. Introduction

Explain why different GPU kernels may benefit from different cache and tag-cache allocations.

## 3. Project Goals

- Build a functional L2/CTC/DRAM-cache simulator.
- Compare fixed and adaptive partitioning policies.
- Evaluate multiple workloads.
- Study the effect of L2 cache organization.

## 4. GPU Memory-Hierarchy Model

Describe:

- L2 cache
- Configurable tag cache
- DRAM cache
- Slower backing memory
- Cache-line sizes
- Dirty data and tag write-backs
- CTC switching costs

## 5. Partitioning Policies

Describe:

- Fixed policies
- Best fixed policy
- Per-kernel oracle
- Proposed adaptive policy (original, sequential trials)
- Improved policy Ours-SW: same-window profiling, informative window, switch-cost threshold (`docs/ADAPTIVE_POLICY_IMPROVEMENT.md`); note it is an idealised upper bound (shadow evaluation, set dueling as future work)
- Reverse trial-order checking
- Periodic re-profiling

## 6. Simulator Validation

Document:

- Hand-checked tests
- Randomized differential testing
- Zero-baseline reporting fix
- Independent adaptive profiling-state fix
- Accounting checks on every run, end-of-run flush, exact L2 match with pycachesim (`docs/SIMULATOR_VALIDATION.md` section 6)
- Flush-only control and robustness sweeps (`docs/ROBUSTNESS_AND_CONTROLS.md`)
- Test results

## 7. Workloads

### 7.1 PageRank

Describe the graph, trace, kernels, and iteration count.

### 7.2 BFS

Describe the graph, BFS levels, trace, and iteration count.

### 7.3 Jacobi

Describe the stencil workload, trace, and iteration count.

### 7.4 SpMV

Describe the sparse matrix-vector multiplication workload and trace.

## 8. Experimental Methodology

Record:

- Machine configuration
- L2 capacity
- L2 associativity
- Number of iterations
- Simulator options
- Warm-up behavior
- Steady-state measurement window
- Output metrics

## 9. PageRank Results

Add the 8-way, 16-way, and 32-way cache results.

Discuss:

- Best fixed policy
- Ours
- Oracle
- Forward/reverse selection differences
- Effect of associativity

## 10. BFS Results

Add the BFS results and discuss adaptive-policy behavior.

## 11. Jacobi Results

Add the Jacobi results and discuss forward/reverse trial selection.

## 12. SpMV Results

Add the SpMV results and discuss the best fixed, adaptive, and oracle policies.

Report the oracle's large gain together with the flush-only control and the input-size sweep: the gain appears only
when the footprint is just above the L2 capacity and is reproduced by flushing L2 ways without any tag-cache benefit.

## 13. Cache Set and Way Analysis

Compare equal-capacity cache organizations:

- 8 ways
- 16 ways
- 32 ways

Explain how changing associativity changes the number of sets and affects traffic.

## 14. Limitations

Discuss:

- Functional traffic model
- Estimated time rather than hardware execution time
- Trial-order sensitivity
- VM memory and runtime limitations
- Difference between simulator results and real GPU behavior

## 15. Conclusion

Summarize the main findings and whether the adaptive policy improved traffic compared with fixed policies.

## 16. Reproducibility

Link to:

- `docs/EXPERIMENT_GUIDE.md`
- `docs/JACOBI_SPMV_WORKLOADS.md`
- `docs/CACHE_SET_WAY_EXPERIMENTS.md`
- `simulator/results/`
