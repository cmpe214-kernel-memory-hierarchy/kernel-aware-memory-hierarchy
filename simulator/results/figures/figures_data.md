Values plotted in the figures. Figure 1a and 2: steady-state DRAM traffic relative to best fixed
(%, negative = less traffic). Figure 1b: |forward - reverse| in percentage points.

| figure | workload | config | policy | value |
|---|---|---|---|---:|
| 1a | PageRank | baseline | Ours, original (fwd) | 0.17% |
| 1a | Graph coloring | baseline | Ours, original (fwd) | 11.72% |
| 1a | GNN | baseline | Ours, original (fwd) | -2.41% |
| 1a | SpMV | baseline | Ours, original (fwd) | 0.15% |
| 1a | Jacobi | baseline | Ours, original (fwd) | 0.14% |
| 1a | BFS | baseline | Ours, original (fwd) | 18.83% |
| 1a | ATAX | baseline | Ours, original (fwd) | -0.18% |
| 1a | Conn. components | baseline | Ours, original (fwd) | -0.00% |
| 1a | Collab. filtering | baseline | Ours, original (fwd) | -0.08% |
| 1a | GMean (no SpMV) | baseline | Ours, original (fwd) | 3.30% |
| 1a | PageRank | baseline | Ours, original (rev) | -2.30% |
| 1a | Graph coloring | baseline | Ours, original (rev) | 1.13% |
| 1a | GNN | baseline | Ours, original (rev) | -2.45% |
| 1a | SpMV | baseline | Ours, original (rev) | 0.13% |
| 1a | Jacobi | baseline | Ours, original (rev) | 0.78% |
| 1a | BFS | baseline | Ours, original (rev) | 2.17% |
| 1a | ATAX | baseline | Ours, original (rev) | -0.19% |
| 1a | Conn. components | baseline | Ours, original (rev) | -0.00% |
| 1a | Collab. filtering | baseline | Ours, original (rev) | -0.08% |
| 1a | GMean (no SpMV) | baseline | Ours, original (rev) | -0.13% |
| 1a | PageRank | baseline | Ours-SW | 0.20% |
| 1a | Graph coloring | baseline | Ours-SW | 3.26% |
| 1a | GNN | baseline | Ours-SW | -2.45% |
| 1a | SpMV | baseline | Ours-SW | 0.13% |
| 1a | Jacobi | baseline | Ours-SW | 0.10% |
| 1a | BFS | baseline | Ours-SW | 0.32% |
| 1a | ATAX | baseline | Ours-SW | -0.19% |
| 1a | Conn. components | baseline | Ours-SW | 0.00% |
| 1a | Collab. filtering | baseline | Ours-SW | -0.08% |
| 1a | GMean (no SpMV) | baseline | Ours-SW | 0.14% |
| 1a | PageRank | baseline | Ours-SWP (proposed) | -2.30% |
| 1a | Graph coloring | baseline | Ours-SWP (proposed) | -5.79% |
| 1a | GNN | baseline | Ours-SWP (proposed) | 0.00% |
| 1a | SpMV | baseline | Ours-SWP (proposed) | -62.27% |
| 1a | Jacobi | baseline | Ours-SWP (proposed) | 0.10% |
| 1a | BFS | baseline | Ours-SWP (proposed) | 0.32% |
| 1a | ATAX | baseline | Ours-SWP (proposed) | -0.19% |
| 1a | Conn. components | baseline | Ours-SWP (proposed) | 0.00% |
| 1a | Collab. filtering | baseline | Ours-SWP (proposed) | -0.08% |
| 1a | GMean (no SpMV) | baseline | Ours-SWP (proposed) | -1.01% |
| 1a | PageRank | baseline | Per-kernel oracle | -2.30% |
| 1a | Graph coloring | baseline | Per-kernel oracle | -5.79% |
| 1a | GNN | baseline | Per-kernel oracle | -2.45% |
| 1a | SpMV | baseline | Per-kernel oracle | -75.02% |
| 1a | Jacobi | baseline | Per-kernel oracle | 0.00% |
| 1a | BFS | baseline | Per-kernel oracle | -0.01% |
| 1a | ATAX | baseline | Per-kernel oracle | -0.19% |
| 1a | Conn. components | baseline | Per-kernel oracle | 0.00% |
| 1a | Collab. filtering | baseline | Per-kernel oracle | -0.08% |
| 1a | GMean (no SpMV) | baseline | Per-kernel oracle | -1.37% |
| 1b | PageRank | baseline | Ours, original | 2.47 |
| 1b | Graph coloring | baseline | Ours, original | 10.59 |
| 1b | GNN | baseline | Ours, original | 0.03 |
| 1b | SpMV | baseline | Ours, original | 0.01 |
| 1b | Jacobi | baseline | Ours, original | 0.64 |
| 1b | BFS | baseline | Ours, original | 16.66 |
| 1b | ATAX | baseline | Ours, original | 0.01 |
| 1b | Conn. components | baseline | Ours, original | 0.00 |
| 1b | Collab. filtering | baseline | Ours, original | 0.00 |
| 1b | PageRank | baseline | Ours-SW | 0.00 |
| 1b | Graph coloring | baseline | Ours-SW | 0.00 |
| 1b | GNN | baseline | Ours-SW | 0.00 |
| 1b | SpMV | baseline | Ours-SW | 0.00 |
| 1b | Jacobi | baseline | Ours-SW | 0.00 |
| 1b | BFS | baseline | Ours-SW | 0.00 |
| 1b | ATAX | baseline | Ours-SW | 0.00 |
| 1b | Conn. components | baseline | Ours-SW | 0.00 |
| 1b | Collab. filtering | baseline | Ours-SW | 0.00 |
| 1b | PageRank | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | Graph coloring | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | GNN | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | SpMV | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | Jacobi | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | BFS | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | ATAX | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | Conn. components | baseline | Ours-SWP (proposed) | 0.00 |
| 1b | Collab. filtering | baseline | Ours-SWP (proposed) | 0.00 |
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
| 2 | Graph coloring | baseline | Ours, original (fwd) | 11.72% |
| 2 | Graph coloring | dc-25% | Ours, original (fwd) | 10.44% |
| 2 | Graph coloring | dc-50% | Ours, original (fwd) | 13.83% |
| 2 | Graph coloring | write-fetch | Ours, original (fwd) | 12.44% |
| 2 | Graph coloring | L2-2MiB | Ours, original (fwd) | 7.14% |
| 2 | Graph coloring | L2-8MiB | Ours, original (fwd) | 19.36% |
| 2 | Graph coloring | baseline | Ours-SWP (proposed) | -5.79% |
| 2 | Graph coloring | dc-25% | Ours-SWP (proposed) | -4.51% |
| 2 | Graph coloring | dc-50% | Ours-SWP (proposed) | -4.14% |
| 2 | Graph coloring | write-fetch | Ours-SWP (proposed) | -4.70% |
| 2 | Graph coloring | L2-2MiB | Ours-SWP (proposed) | 0.00% |
| 2 | Graph coloring | L2-8MiB | Ours-SWP (proposed) | 0.15% |
| 2 | Graph coloring | baseline | Per-kernel oracle | -5.79% |
| 2 | Graph coloring | dc-25% | Per-kernel oracle | -4.51% |
| 2 | Graph coloring | dc-50% | Per-kernel oracle | -4.14% |
| 2 | Graph coloring | write-fetch | Per-kernel oracle | -4.70% |
| 2 | Graph coloring | L2-2MiB | Per-kernel oracle | 0.00% |
| 2 | Graph coloring | L2-8MiB | Per-kernel oracle | -9.94% |
| 2 | GNN | baseline | Ours, original (fwd) | -2.41% |
| 2 | GNN | dc-25% | Ours, original (fwd) | -2.40% |
| 2 | GNN | dc-50% | Ours, original (fwd) | -2.19% |
| 2 | GNN | write-fetch | Ours, original (fwd) | -2.40% |
| 2 | GNN | L2-2MiB | Ours, original (fwd) | 0.00% |
| 2 | GNN | L2-8MiB | Ours, original (fwd) | 25.51% |
| 2 | GNN | baseline | Ours-SWP (proposed) | 0.00% |
| 2 | GNN | dc-25% | Ours-SWP (proposed) | -0.00% |
| 2 | GNN | dc-50% | Ours-SWP (proposed) | -0.00% |
| 2 | GNN | write-fetch | Ours-SWP (proposed) | 0.00% |
| 2 | GNN | L2-2MiB | Ours-SWP (proposed) | 1.28% |
| 2 | GNN | L2-8MiB | Ours-SWP (proposed) | 1020.29% |
| 2 | GNN | baseline | Per-kernel oracle | -2.45% |
| 2 | GNN | dc-25% | Per-kernel oracle | -2.43% |
| 2 | GNN | dc-50% | Per-kernel oracle | -2.23% |
| 2 | GNN | write-fetch | Per-kernel oracle | -2.44% |
| 2 | GNN | L2-2MiB | Per-kernel oracle | 0.00% |
| 2 | GNN | L2-8MiB | Per-kernel oracle | 0.00% |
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
| 2 | ATAX | baseline | Ours, original (fwd) | -0.18% |
| 2 | ATAX | dc-25% | Ours, original (fwd) | -0.19% |
| 2 | ATAX | dc-50% | Ours, original (fwd) | -0.11% |
| 2 | ATAX | write-fetch | Ours, original (fwd) | -0.18% |
| 2 | ATAX | L2-2MiB | Ours, original (fwd) | -0.04% |
| 2 | ATAX | L2-8MiB | Ours, original (fwd) | -0.48% |
| 2 | ATAX | baseline | Ours-SWP (proposed) | -0.19% |
| 2 | ATAX | dc-25% | Ours-SWP (proposed) | -0.19% |
| 2 | ATAX | dc-50% | Ours-SWP (proposed) | -0.12% |
| 2 | ATAX | write-fetch | Ours-SWP (proposed) | -0.19% |
| 2 | ATAX | L2-2MiB | Ours-SWP (proposed) | -0.04% |
| 2 | ATAX | L2-8MiB | Ours-SWP (proposed) | -0.50% |
| 2 | ATAX | baseline | Per-kernel oracle | -0.19% |
| 2 | ATAX | dc-25% | Per-kernel oracle | -0.19% |
| 2 | ATAX | dc-50% | Per-kernel oracle | -0.12% |
| 2 | ATAX | write-fetch | Per-kernel oracle | -0.19% |
| 2 | ATAX | L2-2MiB | Per-kernel oracle | -0.04% |
| 2 | ATAX | L2-8MiB | Per-kernel oracle | -0.50% |
| 2 | Conn. components | baseline | Ours, original (fwd) | -0.00% |
| 2 | Conn. components | dc-25% | Ours, original (fwd) | -0.00% |
| 2 | Conn. components | dc-50% | Ours, original (fwd) | -0.00% |
| 2 | Conn. components | write-fetch | Ours, original (fwd) | -0.00% |
| 2 | Conn. components | L2-2MiB | Ours, original (fwd) | -0.00% |
| 2 | Conn. components | L2-8MiB | Ours, original (fwd) | -0.01% |
| 2 | Conn. components | baseline | Ours-SWP (proposed) | 0.00% |
| 2 | Conn. components | dc-25% | Ours-SWP (proposed) | 0.00% |
| 2 | Conn. components | dc-50% | Ours-SWP (proposed) | 0.00% |
| 2 | Conn. components | write-fetch | Ours-SWP (proposed) | -0.01% |
| 2 | Conn. components | L2-2MiB | Ours-SWP (proposed) | 0.00% |
| 2 | Conn. components | L2-8MiB | Ours-SWP (proposed) | 0.00% |
| 2 | Conn. components | baseline | Per-kernel oracle | 0.00% |
| 2 | Conn. components | dc-25% | Per-kernel oracle | 0.00% |
| 2 | Conn. components | dc-50% | Per-kernel oracle | 0.00% |
| 2 | Conn. components | write-fetch | Per-kernel oracle | -0.01% |
| 2 | Conn. components | L2-2MiB | Per-kernel oracle | 0.00% |
| 2 | Conn. components | L2-8MiB | Per-kernel oracle | 0.00% |
| 2 | Collab. filtering | baseline | Ours, original (fwd) | -0.08% |
| 2 | Collab. filtering | dc-25% | Ours, original (fwd) | -0.04% |
| 2 | Collab. filtering | dc-50% | Ours, original (fwd) | -0.00% |
| 2 | Collab. filtering | write-fetch | Ours, original (fwd) | -0.10% |
| 2 | Collab. filtering | L2-2MiB | Ours, original (fwd) | -0.44% |
| 2 | Collab. filtering | L2-8MiB | Ours, original (fwd) | -0.00% |
| 2 | Collab. filtering | baseline | Ours-SWP (proposed) | -0.08% |
| 2 | Collab. filtering | dc-25% | Ours-SWP (proposed) | -0.04% |
| 2 | Collab. filtering | dc-50% | Ours-SWP (proposed) | -0.00% |
| 2 | Collab. filtering | write-fetch | Ours-SWP (proposed) | -0.10% |
| 2 | Collab. filtering | L2-2MiB | Ours-SWP (proposed) | -0.44% |
| 2 | Collab. filtering | L2-8MiB | Ours-SWP (proposed) | 0.00% |
| 2 | Collab. filtering | baseline | Per-kernel oracle | -0.08% |
| 2 | Collab. filtering | dc-25% | Per-kernel oracle | -0.04% |
| 2 | Collab. filtering | dc-50% | Per-kernel oracle | -0.00% |
| 2 | Collab. filtering | write-fetch | Per-kernel oracle | -0.10% |
| 2 | Collab. filtering | L2-2MiB | Per-kernel oracle | -0.44% |
| 2 | Collab. filtering | L2-8MiB | Per-kernel oracle | 0.00% |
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
| 4 | PageRank | base | Ours | 0.17% |
| 4 | PageRank | base | Ours (reverse trials) | -2.30% |
| 4 | PageRank | base | Ours-SW | 0.20% |
| 4 | PageRank | base | Ours-SWP | -2.30% |
| 4 | PageRank | base | Per-kernel oracle | -2.30% |
| 4 | PageRank | base | Flush-only control | 0.27% |
| 4 | PageRank | DC 25% | Ours | 2.31% |
| 4 | PageRank | DC 25% | Ours (reverse trials) | -1.43% |
| 4 | PageRank | DC 25% | Ours-SW | 2.30% |
| 4 | PageRank | DC 25% | Ours-SWP | -2.18% |
| 4 | PageRank | DC 25% | Per-kernel oracle | -2.19% |
| 4 | PageRank | DC 25% | Flush-only control | 0.28% |
| 4 | PageRank | DC 50% | Ours | 1.99% |
| 4 | PageRank | DC 50% | Ours (reverse trials) | -2.27% |
| 4 | PageRank | DC 50% | Ours-SW | 1.98% |
| 4 | PageRank | DC 50% | Ours-SWP | -2.33% |
| 4 | PageRank | DC 50% | Per-kernel oracle | -2.33% |
| 4 | PageRank | DC 50% | Flush-only control | 0.46% |
| 4 | PageRank | wr-fetch | Ours | -0.04% |
| 4 | PageRank | wr-fetch | Ours (reverse trials) | -0.48% |
| 4 | PageRank | wr-fetch | Ours-SW | -0.02% |
| 4 | PageRank | wr-fetch | Ours-SWP | -0.49% |
| 4 | PageRank | wr-fetch | Per-kernel oracle | -0.49% |
| 4 | PageRank | wr-fetch | Flush-only control | 3.05% |
| 4 | PageRank | L2 4M | Ours | -0.22% |
| 4 | PageRank | L2 4M | Ours (reverse trials) | -0.22% |
| 4 | PageRank | L2 4M | Ours-SW | -0.22% |
| 4 | PageRank | L2 4M | Ours-SWP | -0.23% |
| 4 | PageRank | L2 4M | Per-kernel oracle | -0.23% |
| 4 | PageRank | L2 4M | Flush-only control | 0.00% |
| 4 | PageRank | L2 16M | Ours | 0.13% |
| 4 | PageRank | L2 16M | Ours (reverse trials) | 0.84% |
| 4 | PageRank | L2 16M | Ours-SW | 0.00% |
| 4 | PageRank | L2 16M | Ours-SWP | 0.00% |
| 4 | PageRank | L2 16M | Per-kernel oracle | 0.00% |
| 4 | PageRank | 8-way | Ours | -1.34% |
| 4 | PageRank | 8-way | Ours (reverse trials) | -1.81% |
| 4 | PageRank | 8-way | Ours-SW | -1.81% |
| 4 | PageRank | 8-way | Ours-SWP | -1.81% |
| 4 | PageRank | 8-way | Per-kernel oracle | -1.81% |
| 4 | PageRank | 8-way | Flush-only control | 0.25% |
| 4 | PageRank | 32-way | Ours | -0.09% |
| 4 | PageRank | 32-way | Ours (reverse trials) | 0.02% |
| 4 | PageRank | 32-way | Ours-SW | 0.00% |
| 4 | PageRank | 32-way | Ours-SWP | -0.12% |
| 4 | PageRank | 32-way | Per-kernel oracle | -0.12% |
| 4 | PageRank | 32-way | Flush-only control | 0.46% |
| 4 | Graph coloring | base | Ours | 11.72% |
| 4 | Graph coloring | base | Ours (reverse trials) | 1.13% |
| 4 | Graph coloring | base | Ours-SW | 3.26% |
| 4 | Graph coloring | base | Ours-SWP | -5.79% |
| 4 | Graph coloring | base | Per-kernel oracle | -5.79% |
| 4 | Graph coloring | base | Flush-only control | 18.41% |
| 4 | Graph coloring | DC 25% | Ours | 10.44% |
| 4 | Graph coloring | DC 25% | Ours (reverse trials) | 3.43% |
| 4 | Graph coloring | DC 25% | Ours-SW | 2.16% |
| 4 | Graph coloring | DC 25% | Ours-SWP | -4.51% |
| 4 | Graph coloring | DC 25% | Per-kernel oracle | -4.51% |
| 4 | Graph coloring | DC 25% | Flush-only control | 18.01% |
| 4 | Graph coloring | DC 50% | Ours | 13.83% |
| 4 | Graph coloring | DC 50% | Ours (reverse trials) | 2.93% |
| 4 | Graph coloring | DC 50% | Ours-SW | 5.27% |
| 4 | Graph coloring | DC 50% | Ours-SWP | -4.14% |
| 4 | Graph coloring | DC 50% | Per-kernel oracle | -4.14% |
| 4 | Graph coloring | DC 50% | Flush-only control | 20.29% |
| 4 | Graph coloring | wr-fetch | Ours | 12.44% |
| 4 | Graph coloring | wr-fetch | Ours (reverse trials) | 0.71% |
| 4 | Graph coloring | wr-fetch | Ours-SW | 3.38% |
| 4 | Graph coloring | wr-fetch | Ours-SWP | -4.70% |
| 4 | Graph coloring | wr-fetch | Per-kernel oracle | -4.70% |
| 4 | Graph coloring | wr-fetch | Flush-only control | 11.10% |
| 4 | Graph coloring | L2 2M | Ours | 7.14% |
| 4 | Graph coloring | L2 2M | Ours (reverse trials) | 0.02% |
| 4 | Graph coloring | L2 2M | Ours-SW | 0.00% |
| 4 | Graph coloring | L2 2M | Ours-SWP | 0.00% |
| 4 | Graph coloring | L2 2M | Per-kernel oracle | 0.00% |
| 4 | Graph coloring | L2 8M | Ours | 19.36% |
| 4 | Graph coloring | L2 8M | Ours (reverse trials) | 15.69% |
| 4 | Graph coloring | L2 8M | Ours-SW | 15.65% |
| 4 | Graph coloring | L2 8M | Ours-SWP | 0.15% |
| 4 | Graph coloring | L2 8M | Per-kernel oracle | -9.94% |
| 4 | Graph coloring | L2 8M | Flush-only control | 31.34% |
| 4 | GNN | base | Ours | -2.41% |
| 4 | GNN | base | Ours (reverse trials) | -2.45% |
| 4 | GNN | base | Ours-SW | -2.45% |
| 4 | GNN | base | Ours-SWP | 0.00% |
| 4 | GNN | base | Per-kernel oracle | -2.45% |
| 4 | GNN | base | Flush-only control | 0.30% |
| 4 | GNN | DC 25% | Ours | -2.40% |
| 4 | GNN | DC 25% | Ours (reverse trials) | -2.43% |
| 4 | GNN | DC 25% | Ours-SW | -2.43% |
| 4 | GNN | DC 25% | Ours-SWP | -0.00% |
| 4 | GNN | DC 25% | Per-kernel oracle | -2.43% |
| 4 | GNN | DC 25% | Flush-only control | 0.30% |
| 4 | GNN | DC 50% | Ours | -2.19% |
| 4 | GNN | DC 50% | Ours (reverse trials) | -2.23% |
| 4 | GNN | DC 50% | Ours-SW | -2.23% |
| 4 | GNN | DC 50% | Ours-SWP | -0.00% |
| 4 | GNN | DC 50% | Per-kernel oracle | -2.23% |
| 4 | GNN | DC 50% | Flush-only control | 0.30% |
| 4 | GNN | wr-fetch | Ours | -2.40% |
| 4 | GNN | wr-fetch | Ours (reverse trials) | -2.44% |
| 4 | GNN | wr-fetch | Ours-SW | -2.44% |
| 4 | GNN | wr-fetch | Ours-SWP | 0.00% |
| 4 | GNN | wr-fetch | Per-kernel oracle | -2.44% |
| 4 | GNN | wr-fetch | Flush-only control | 0.32% |
| 4 | GNN | L2 2M | Ours | 0.00% |
| 4 | GNN | L2 2M | Ours (reverse trials) | -0.00% |
| 4 | GNN | L2 2M | Ours-SW | 0.00% |
| 4 | GNN | L2 2M | Ours-SWP | 1.28% |
| 4 | GNN | L2 2M | Per-kernel oracle | 0.00% |
| 4 | GNN | L2 8M | Ours | 25.51% |
| 4 | GNN | L2 8M | Ours (reverse trials) | 3342.20% |
| 4 | GNN | L2 8M | Ours-SW | 1018.14% |
| 4 | GNN | L2 8M | Ours-SWP | 1020.29% |
| 4 | GNN | L2 8M | Per-kernel oracle | 0.00% |
| 4 | SpMV | base | Ours | 0.15% |
| 4 | SpMV | base | Ours (reverse trials) | 0.13% |
| 4 | SpMV | base | Ours-SW | 0.13% |
| 4 | SpMV | base | Ours-SWP | -62.27% |
| 4 | SpMV | base | Per-kernel oracle | -75.02% |
| 4 | SpMV | base | Flush-only control | -77.90% |
| 4 | SpMV | DC 25% | Ours | 0.16% |
| 4 | SpMV | DC 25% | Ours (reverse trials) | 0.15% |
| 4 | SpMV | DC 25% | Ours-SW | 0.15% |
| 4 | SpMV | DC 25% | Ours-SWP | -63.10% |
| 4 | SpMV | DC 25% | Per-kernel oracle | -77.34% |
| 4 | SpMV | DC 25% | Flush-only control | -81.04% |
| 4 | SpMV | DC 50% | Ours | 0.43% |
| 4 | SpMV | DC 50% | Ours (reverse trials) | 0.28% |
| 4 | SpMV | DC 50% | Ours-SW | 0.41% |
| 4 | SpMV | DC 50% | Ours-SWP | -67.11% |
| 4 | SpMV | DC 50% | Per-kernel oracle | -78.28% |
| 4 | SpMV | DC 50% | Flush-only control | -80.92% |
| 4 | SpMV | wr-fetch | Ours | 0.50% |
| 4 | SpMV | wr-fetch | Ours (reverse trials) | 0.48% |
| 4 | SpMV | wr-fetch | Ours-SW | 0.54% |
| 4 | SpMV | wr-fetch | Ours-SWP | -62.28% |
| 4 | SpMV | wr-fetch | Per-kernel oracle | -75.03% |
| 4 | SpMV | wr-fetch | Flush-only control | -77.91% |
| 4 | SpMV | L2 2M | Ours | 0.01% |
| 4 | SpMV | L2 2M | Ours (reverse trials) | 0.01% |
| 4 | SpMV | L2 2M | Ours-SW | 0.00% |
| 4 | SpMV | L2 2M | Ours-SWP | 0.00% |
| 4 | SpMV | L2 2M | Per-kernel oracle | 0.00% |
| 4 | Jacobi | base | Ours | 0.14% |
| 4 | Jacobi | base | Ours (reverse trials) | 0.78% |
| 4 | Jacobi | base | Ours-SW | 0.10% |
| 4 | Jacobi | base | Ours-SWP | 0.10% |
| 4 | Jacobi | base | Per-kernel oracle | 0.00% |
| 4 | Jacobi | DC 25% | Ours | 0.00% |
| 4 | Jacobi | DC 25% | Ours (reverse trials) | -0.00% |
| 4 | Jacobi | DC 25% | Ours-SW | 0.00% |
| 4 | Jacobi | DC 25% | Ours-SWP | 0.00% |
| 4 | Jacobi | DC 25% | Per-kernel oracle | 0.00% |
| 4 | Jacobi | DC 50% | Ours | 0.00% |
| 4 | Jacobi | DC 50% | Ours (reverse trials) | -0.02% |
| 4 | Jacobi | DC 50% | Ours-SW | 0.00% |
| 4 | Jacobi | DC 50% | Ours-SWP | 0.00% |
| 4 | Jacobi | DC 50% | Per-kernel oracle | 0.00% |
| 4 | Jacobi | wr-fetch | Ours | 0.00% |
| 4 | Jacobi | wr-fetch | Ours (reverse trials) | -0.01% |
| 4 | Jacobi | wr-fetch | Ours-SW | 0.00% |
| 4 | Jacobi | wr-fetch | Ours-SWP | 0.00% |
| 4 | Jacobi | wr-fetch | Per-kernel oracle | 0.00% |
| 4 | Jacobi | L2 2M | Ours | 0.14% |
| 4 | Jacobi | L2 2M | Ours (reverse trials) | 0.01% |
| 4 | Jacobi | L2 2M | Ours-SW | 0.00% |
| 4 | Jacobi | L2 2M | Ours-SWP | 0.00% |
| 4 | Jacobi | L2 2M | Per-kernel oracle | 0.00% |
| 4 | BFS | base | Ours | 18.83% |
| 4 | BFS | base | Ours (reverse trials) | 2.17% |
| 4 | BFS | base | Ours-SW | 0.32% |
| 4 | BFS | base | Ours-SWP | 0.32% |
| 4 | BFS | base | Per-kernel oracle | -0.01% |
| 4 | BFS | base | Flush-only control | 0.19% |
| 4 | BFS | DC 25% | Ours | 18.74% |
| 4 | BFS | DC 25% | Ours (reverse trials) | 1.92% |
| 4 | BFS | DC 25% | Ours-SW | 0.18% |
| 4 | BFS | DC 25% | Ours-SWP | 0.18% |
| 4 | BFS | DC 25% | Per-kernel oracle | -0.01% |
| 4 | BFS | DC 25% | Flush-only control | 0.18% |
| 4 | BFS | DC 50% | Ours | 18.54% |
| 4 | BFS | DC 50% | Ours (reverse trials) | 2.22% |
| 4 | BFS | DC 50% | Ours-SW | 0.38% |
| 4 | BFS | DC 50% | Ours-SWP | 0.38% |
| 4 | BFS | DC 50% | Per-kernel oracle | -0.01% |
| 4 | BFS | DC 50% | Flush-only control | 0.21% |
| 4 | BFS | wr-fetch | Ours | 18.43% |
| 4 | BFS | wr-fetch | Ours (reverse trials) | 0.73% |
| 4 | BFS | wr-fetch | Ours-SW | 0.40% |
| 4 | BFS | wr-fetch | Ours-SWP | 0.40% |
| 4 | BFS | wr-fetch | Per-kernel oracle | -0.02% |
| 4 | BFS | wr-fetch | Flush-only control | 0.46% |
| 4 | BFS | L2 2M | Ours | 16.84% |
| 4 | BFS | L2 2M | Ours (reverse trials) | 7.83% |
| 4 | BFS | L2 2M | Ours-SW | 6.26% |
| 4 | BFS | L2 2M | Ours-SWP | 6.26% |
| 4 | BFS | L2 2M | Per-kernel oracle | -0.04% |
| 4 | BFS | L2 2M | Flush-only control | 0.18% |
| 4 | BFS | L2 8M | Ours | 17.61% |
| 4 | BFS | L2 8M | Ours (reverse trials) | 3.57% |
| 4 | BFS | L2 8M | Ours-SW | 1.84% |
| 4 | BFS | L2 8M | Ours-SWP | 1.84% |
| 4 | BFS | L2 8M | Per-kernel oracle | -0.03% |
| 4 | BFS | L2 8M | Flush-only control | 0.03% |
| 4 | ATAX | base | Ours | -0.18% |
| 4 | ATAX | base | Ours (reverse trials) | -0.19% |
| 4 | ATAX | base | Ours-SW | -0.19% |
| 4 | ATAX | base | Ours-SWP | -0.19% |
| 4 | ATAX | base | Per-kernel oracle | -0.19% |
| 4 | ATAX | base | Flush-only control | 9.75% |
| 4 | ATAX | DC 25% | Ours | -0.19% |
| 4 | ATAX | DC 25% | Ours (reverse trials) | -0.20% |
| 4 | ATAX | DC 25% | Ours-SW | -0.19% |
| 4 | ATAX | DC 25% | Ours-SWP | -0.19% |
| 4 | ATAX | DC 25% | Per-kernel oracle | -0.19% |
| 4 | ATAX | DC 25% | Flush-only control | 0.06% |
| 4 | ATAX | DC 50% | Ours | -0.11% |
| 4 | ATAX | DC 50% | Ours (reverse trials) | -0.13% |
| 4 | ATAX | DC 50% | Ours-SW | -0.12% |
| 4 | ATAX | DC 50% | Ours-SWP | -0.12% |
| 4 | ATAX | DC 50% | Per-kernel oracle | -0.12% |
| 4 | ATAX | DC 50% | Flush-only control | 9.73% |
| 4 | ATAX | wr-fetch | Ours | -0.18% |
| 4 | ATAX | wr-fetch | Ours (reverse trials) | -0.19% |
| 4 | ATAX | wr-fetch | Ours-SW | -0.19% |
| 4 | ATAX | wr-fetch | Ours-SWP | -0.19% |
| 4 | ATAX | wr-fetch | Per-kernel oracle | -0.19% |
| 4 | ATAX | wr-fetch | Flush-only control | 9.75% |
| 4 | ATAX | L2 2M | Ours | -0.04% |
| 4 | ATAX | L2 2M | Ours (reverse trials) | -0.04% |
| 4 | ATAX | L2 2M | Ours-SW | -0.04% |
| 4 | ATAX | L2 2M | Ours-SWP | -0.04% |
| 4 | ATAX | L2 2M | Per-kernel oracle | -0.04% |
| 4 | ATAX | L2 2M | Flush-only control | 0.29% |
| 4 | ATAX | L2 8M | Ours | -0.48% |
| 4 | ATAX | L2 8M | Ours (reverse trials) | -0.50% |
| 4 | ATAX | L2 8M | Ours-SW | -0.50% |
| 4 | ATAX | L2 8M | Ours-SWP | -0.50% |
| 4 | ATAX | L2 8M | Per-kernel oracle | -0.50% |
| 4 | ATAX | L2 8M | Flush-only control | 8.90% |
| 4 | Conn. components | base | Ours | -0.00% |
| 4 | Conn. components | base | Ours (reverse trials) | -0.00% |
| 4 | Conn. components | base | Ours-SW | 0.00% |
| 4 | Conn. components | base | Ours-SWP | 0.00% |
| 4 | Conn. components | base | Per-kernel oracle | 0.00% |
| 4 | Conn. components | DC 25% | Ours | -0.00% |
| 4 | Conn. components | DC 25% | Ours (reverse trials) | -0.00% |
| 4 | Conn. components | DC 25% | Ours-SW | 0.00% |
| 4 | Conn. components | DC 25% | Ours-SWP | 0.00% |
| 4 | Conn. components | DC 25% | Per-kernel oracle | 0.00% |
| 4 | Conn. components | DC 50% | Ours | -0.00% |
| 4 | Conn. components | DC 50% | Ours (reverse trials) | -0.00% |
| 4 | Conn. components | DC 50% | Ours-SW | 0.00% |
| 4 | Conn. components | DC 50% | Ours-SWP | 0.00% |
| 4 | Conn. components | DC 50% | Per-kernel oracle | 0.00% |
| 4 | Conn. components | wr-fetch | Ours | -0.00% |
| 4 | Conn. components | wr-fetch | Ours (reverse trials) | -0.00% |
| 4 | Conn. components | wr-fetch | Ours-SW | 0.00% |
| 4 | Conn. components | wr-fetch | Ours-SWP | -0.01% |
| 4 | Conn. components | wr-fetch | Per-kernel oracle | -0.01% |
| 4 | Conn. components | wr-fetch | Flush-only control | 0.00% |
| 4 | Conn. components | L2 2M | Ours | -0.00% |
| 4 | Conn. components | L2 2M | Ours (reverse trials) | -0.00% |
| 4 | Conn. components | L2 2M | Ours-SW | 0.00% |
| 4 | Conn. components | L2 2M | Ours-SWP | 0.00% |
| 4 | Conn. components | L2 2M | Per-kernel oracle | 0.00% |
| 4 | Conn. components | L2 8M | Ours | -0.01% |
| 4 | Conn. components | L2 8M | Ours (reverse trials) | 0.00% |
| 4 | Conn. components | L2 8M | Ours-SW | 0.00% |
| 4 | Conn. components | L2 8M | Ours-SWP | 0.00% |
| 4 | Conn. components | L2 8M | Per-kernel oracle | 0.00% |
| 4 | Collab. filtering | base | Ours | -0.08% |
| 4 | Collab. filtering | base | Ours (reverse trials) | -0.08% |
| 4 | Collab. filtering | base | Ours-SW | -0.08% |
| 4 | Collab. filtering | base | Ours-SWP | -0.08% |
| 4 | Collab. filtering | base | Per-kernel oracle | -0.08% |
| 4 | Collab. filtering | base | Flush-only control | 0.07% |
| 4 | Collab. filtering | DC 25% | Ours | -0.04% |
| 4 | Collab. filtering | DC 25% | Ours (reverse trials) | -0.04% |
| 4 | Collab. filtering | DC 25% | Ours-SW | -0.04% |
| 4 | Collab. filtering | DC 25% | Ours-SWP | -0.04% |
| 4 | Collab. filtering | DC 25% | Per-kernel oracle | -0.04% |
| 4 | Collab. filtering | DC 25% | Flush-only control | 0.07% |
| 4 | Collab. filtering | DC 50% | Ours | -0.00% |
| 4 | Collab. filtering | DC 50% | Ours (reverse trials) | -0.00% |
| 4 | Collab. filtering | DC 50% | Ours-SW | -0.00% |
| 4 | Collab. filtering | DC 50% | Ours-SWP | -0.00% |
| 4 | Collab. filtering | DC 50% | Per-kernel oracle | -0.00% |
| 4 | Collab. filtering | DC 50% | Flush-only control | 0.18% |
| 4 | Collab. filtering | wr-fetch | Ours | -0.10% |
| 4 | Collab. filtering | wr-fetch | Ours (reverse trials) | -0.10% |
| 4 | Collab. filtering | wr-fetch | Ours-SW | -0.10% |
| 4 | Collab. filtering | wr-fetch | Ours-SWP | -0.10% |
| 4 | Collab. filtering | wr-fetch | Per-kernel oracle | -0.10% |
| 4 | Collab. filtering | wr-fetch | Flush-only control | 0.16% |
| 4 | Collab. filtering | L2 2M | Ours | -0.44% |
| 4 | Collab. filtering | L2 2M | Ours (reverse trials) | -0.44% |
| 4 | Collab. filtering | L2 2M | Ours-SW | -0.44% |
| 4 | Collab. filtering | L2 2M | Ours-SWP | -0.44% |
| 4 | Collab. filtering | L2 2M | Per-kernel oracle | -0.44% |
| 4 | Collab. filtering | L2 2M | Flush-only control | 0.03% |
| 4 | Collab. filtering | L2 8M | Ours | -0.00% |
| 4 | Collab. filtering | L2 8M | Ours (reverse trials) | 0.00% |
| 4 | Collab. filtering | L2 8M | Ours-SW | 0.00% |
| 4 | Collab. filtering | L2 8M | Ours-SWP | 0.00% |
| 4 | Collab. filtering | L2 8M | Per-kernel oracle | 0.00% |
