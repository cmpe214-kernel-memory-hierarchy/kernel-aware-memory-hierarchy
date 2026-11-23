Values plotted in the figures. Figure 1a and 2: steady-state DRAM traffic relative to best fixed
(%, negative = less traffic). Figure 1b: |forward - reverse| in percentage points.

| figure | workload | config | policy | value |
|---|---|---|---|---:|
| 1a | PageRank | baseline | Ours, original (fwd) | 0.17% |
| 1a | SpMV | baseline | Ours, original (fwd) | 0.15% |
| 1a | Jacobi | baseline | Ours, original (fwd) | 0.14% |
| 1a | BFS | baseline | Ours, original (fwd) | 18.83% |
| 1a | GMean | baseline | Ours, original (fwd) | 4.53% |
| 1a | PageRank | baseline | Ours, original (rev) | -2.30% |
| 1a | SpMV | baseline | Ours, original (rev) | 0.13% |
| 1a | Jacobi | baseline | Ours, original (rev) | 0.78% |
| 1a | BFS | baseline | Ours, original (rev) | 2.17% |
| 1a | GMean | baseline | Ours, original (rev) | 0.18% |
| 1a | PageRank | baseline | Ours-SW | 0.20% |
| 1a | SpMV | baseline | Ours-SW | 0.13% |
| 1a | Jacobi | baseline | Ours-SW | 0.10% |
| 1a | BFS | baseline | Ours-SW | 0.32% |
| 1a | GMean | baseline | Ours-SW | 0.19% |
| 1a | PageRank | baseline | Ours-SWP (proposed) | -2.30% |
| 1a | SpMV | baseline | Ours-SWP (proposed) | -62.27% |
| 1a | Jacobi | baseline | Ours-SWP (proposed) | 0.10% |
| 1a | BFS | baseline | Ours-SWP (proposed) | 0.32% |
| 1a | GMean | baseline | Ours-SWP (proposed) | -22.00% |
| 1a | PageRank | baseline | Per-kernel oracle | -2.30% |
| 1a | SpMV | baseline | Per-kernel oracle | -75.02% |
| 1a | Jacobi | baseline | Per-kernel oracle | 0.00% |
| 1a | BFS | baseline | Per-kernel oracle | -0.01% |
| 1a | GMean | baseline | Per-kernel oracle | -29.72% |
| 1b | PageRank | baseline | Ours, original | 2.47 |
| 1b | SpMV | baseline | Ours, original | 0.01 |
| 1b | Jacobi | baseline | Ours, original | 0.64 |
| 1b | BFS | baseline | Ours, original | 16.66 |
| 1b | PageRank | baseline | Ours-SW | 0.00 |
| 1b | SpMV | baseline | Ours-SW | 0.00 |
| 1b | Jacobi | baseline | Ours-SW | 0.00 |
| 1b | BFS | baseline | Ours-SW | 0.00 |
| 1b | PageRank | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | SpMV | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | Jacobi | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | BFS | baseline | Ours-SWP (proposed) | 0.00 |
| 2 | PageRank | baseline | Ours, original (fwd) | 0.17% |
| 2 | PageRank | dc-25% | Ours, original (fwd) | 2.31% |
| 2 | PageRank | dc-50% | Ours, original (fwd) | 1.99% |
| 2 | PageRank | write-fetch | Ours, original (fwd) | -0.04% |
| 2 | PageRank | L2-4MiB | Ours, original (fwd) | -0.22% |
| 2 | PageRank | L2-16MiB | Ours, original (fwd) | 0.13% |
| 2 | PageRank | baseline | Ours-SWP (proposed) | -2.30% |
| 2 | PageRank | dc-25% | Ours-SWP (proposed) | -2.18% |
| 2 | PageRank | dc-50% | Ours-SWP (proposed) | -2.33% |
| 2 | PageRank | write-fetch | Ours-SWP (proposed) | -0.49% |
| 2 | PageRank | L2-4MiB | Ours-SWP (proposed) | -0.23% |
| 2 | PageRank | L2-16MiB | Ours-SWP (proposed) | 0.00% |
| 2 | PageRank | baseline | Per-kernel oracle | -2.30% |
| 2 | PageRank | dc-25% | Per-kernel oracle | -2.19% |
| 2 | PageRank | dc-50% | Per-kernel oracle | -2.33% |
| 2 | PageRank | write-fetch | Per-kernel oracle | -0.49% |
| 2 | PageRank | L2-4MiB | Per-kernel oracle | -0.23% |
| 2 | PageRank | L2-16MiB | Per-kernel oracle | 0.00% |
| 2 | SpMV | baseline | Ours, original (fwd) | 0.15% |
| 2 | SpMV | dc-25% | Ours, original (fwd) | 0.16% |
| 2 | SpMV | dc-50% | Ours, original (fwd) | 0.43% |
| 2 | SpMV | write-fetch | Ours, original (fwd) | 0.50% |
| 2 | SpMV | L2-2MiB | Ours, original (fwd) | 0.01% |
| 2 | SpMV | baseline | Ours-SWP (proposed) | -62.27% |
| 2 | SpMV | dc-25% | Ours-SWP (proposed) | -63.10% |
| 2 | SpMV | dc-50% | Ours-SWP (proposed) | -67.11% |
| 2 | SpMV | write-fetch | Ours-SWP (proposed) | -62.28% |
| 2 | SpMV | L2-2MiB | Ours-SWP (proposed) | 0.00% |
| 2 | SpMV | baseline | Per-kernel oracle | -75.02% |
| 2 | SpMV | dc-25% | Per-kernel oracle | -77.34% |
| 2 | SpMV | dc-50% | Per-kernel oracle | -78.28% |
| 2 | SpMV | write-fetch | Per-kernel oracle | -75.03% |
| 2 | SpMV | L2-2MiB | Per-kernel oracle | 0.00% |
| 2 | Jacobi | baseline | Ours, original (fwd) | 0.14% |
| 2 | Jacobi | dc-25% | Ours, original (fwd) | 0.00% |
| 2 | Jacobi | dc-50% | Ours, original (fwd) | 0.00% |
| 2 | Jacobi | write-fetch | Ours, original (fwd) | 0.00% |
| 2 | Jacobi | L2-2MiB | Ours, original (fwd) | 0.14% |
| 2 | Jacobi | baseline | Ours-SWP (proposed) | 0.10% |
| 2 | Jacobi | dc-25% | Ours-SWP (proposed) | 0.00% |
| 2 | Jacobi | dc-50% | Ours-SWP (proposed) | 0.00% |
| 2 | Jacobi | write-fetch | Ours-SWP (proposed) | 0.00% |
| 2 | Jacobi | L2-2MiB | Ours-SWP (proposed) | 0.00% |
| 2 | Jacobi | baseline | Per-kernel oracle | 0.00% |
| 2 | Jacobi | dc-25% | Per-kernel oracle | 0.00% |
| 2 | Jacobi | dc-50% | Per-kernel oracle | 0.00% |
| 2 | Jacobi | write-fetch | Per-kernel oracle | 0.00% |
| 2 | Jacobi | L2-2MiB | Per-kernel oracle | 0.00% |
| 2 | BFS | baseline | Ours, original (fwd) | 18.83% |
| 2 | BFS | dc-25% | Ours, original (fwd) | 18.74% |
| 2 | BFS | dc-50% | Ours, original (fwd) | 18.54% |
| 2 | BFS | write-fetch | Ours, original (fwd) | 18.43% |
| 2 | BFS | L2-2MiB | Ours, original (fwd) | 16.84% |
| 2 | BFS | L2-8MiB | Ours, original (fwd) | 17.61% |
| 2 | BFS | baseline | Ours-SWP (proposed) | 0.32% |
| 2 | BFS | dc-25% | Ours-SWP (proposed) | 0.18% |
| 2 | BFS | dc-50% | Ours-SWP (proposed) | 0.38% |
| 2 | BFS | write-fetch | Ours-SWP (proposed) | 0.40% |
| 2 | BFS | L2-2MiB | Ours-SWP (proposed) | 6.26% |
| 2 | BFS | L2-8MiB | Ours-SWP (proposed) | 1.84% |
| 2 | BFS | baseline | Per-kernel oracle | -0.01% |
| 2 | BFS | dc-25% | Per-kernel oracle | -0.01% |
| 2 | BFS | dc-50% | Per-kernel oracle | -0.01% |
| 2 | BFS | write-fetch | Per-kernel oracle | -0.02% |
| 2 | BFS | L2-2MiB | Per-kernel oracle | -0.04% |
| 2 | BFS | L2-8MiB | Per-kernel oracle | -0.03% |
| 3 | PageRank | 8-way | Ours, original (fwd) | -1.34% |
| 3 | PageRank | 16-way | Ours, original (fwd) | 0.17% |
| 3 | PageRank | 32-way | Ours, original (fwd) | -0.09% |
| 3 | PageRank | 8-way | Ours, original (rev) | -1.81% |
| 3 | PageRank | 16-way | Ours, original (rev) | -2.30% |
| 3 | PageRank | 32-way | Ours, original (rev) | 0.02% |
| 3 | PageRank | 8-way | Ours-SW | -1.81% |
| 3 | PageRank | 16-way | Ours-SW | 0.20% |
| 3 | PageRank | 32-way | Ours-SW | 0.00% |
| 3 | PageRank | 8-way | Ours-SWP (proposed) | -1.81% |
| 3 | PageRank | 16-way | Ours-SWP (proposed) | -2.30% |
| 3 | PageRank | 32-way | Ours-SWP (proposed) | -0.12% |
| 3 | PageRank | 8-way | Per-kernel oracle | -1.81% |
| 3 | PageRank | 16-way | Per-kernel oracle | -2.30% |
| 3 | PageRank | 32-way | Per-kernel oracle | -0.12% |
