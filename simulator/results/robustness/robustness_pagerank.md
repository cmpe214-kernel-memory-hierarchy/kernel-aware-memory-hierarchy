Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pagerank | baseline | 0<1<2<4 | 0,0 | 2690.22 | 1,2 | +0.17% | 0,1 | -2.30% | NO | 1,2 | +0.20% | yes | 0,1 | -2.30% | yes | 0,1 | -2.30% | +0.27% | 0.08 |
| pagerank | dc-25% | 0<1<2<4 | 0,0 | 2699.76 | 1,2 | +2.31% | 0,4 | -1.43% | NO | 1,2 | +2.30% | yes | 0,2 | -2.18% | yes | 0,1 | -2.19% | +0.28% | 0.07 |
| pagerank | dc-50% | 0<1<2<4 | 0,0 | 2755.74 | 1,2 | +1.99% | 0,1 | -2.27% | NO | 1,2 | +1.98% | yes | 0,2 | -2.33% | yes | 0,2 | -2.33% | +0.46% | 0.10 |
| pagerank | write-fetch | 1<0<2<4 | 1,1 | 3441.08 | 1,2 | -0.04% | 0,1 | -0.48% | NO | 1,2 | -0.02% | yes | 0,1 | -0.49% | yes | 0,1 | -0.49% | +3.05% | 3.47 |
| pagerank | L2-4MiB | 0<1<2<4 | 0,0 | 31680.50 | 0,1 | -0.22% | 0,1 | -0.22% | yes | 0,1 | -0.22% | yes | 0,4 | -0.23% | yes | 0,4 | -0.23% | +0.00% | 0.03 |
| pagerank | L2-16MiB | 1<2<4<0 | 1,1 | 1729.96 | 1,1 | +0.13% | 2,2 | +0.84% | NO | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 0.12 |
