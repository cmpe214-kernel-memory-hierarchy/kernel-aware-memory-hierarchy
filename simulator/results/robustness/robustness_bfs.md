Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bfs | baseline | 2<1<4<0 | 2,2 | 135.31 | 0,0 | +18.83% | 4,1 | +2.17% | NO | 4,4 | +0.32% | yes | 4,4 | +0.32% | yes | 2,4 | -0.01% | +0.19% | 0.31 |
| bfs | dc-25% | 2<1<4<0 | 2,2 | 140.68 | 0,0 | +18.74% | 4,1 | +1.92% | NO | 4,4 | +0.18% | yes | 4,4 | +0.18% | yes | 2,4 | -0.01% | +0.18% | 0.29 |
| bfs | dc-50% | 2<1<4<0 | 2,2 | 128.44 | 0,0 | +18.54% | 4,1 | +2.22% | NO | 4,4 | +0.38% | yes | 4,4 | +0.38% | yes | 2,4 | -0.01% | +0.21% | 0.32 |
| bfs | write-fetch | 2<1<4<0 | 2,2 | 142.99 | 0,0 | +18.43% | 4,2 | +0.73% | NO | 4,4 | +0.40% | yes | 4,4 | +0.40% | yes | 2,4 | -0.02% | +0.46% | 0.33 |
| bfs | L2-2MiB | 1<2<4<0 | 1,1 | 144.30 | 0,0 | +16.84% | 4,1 | +7.83% | NO | 4,4 | +6.26% | yes | 4,4 | +6.26% | yes | 1,2 | -0.04% | +0.18% | 0.60 |
| bfs | L2-8MiB | 1<2<4<0 | 1,1 | 128.20 | 0,0 | +17.61% | 4,1 | +3.57% | NO | 4,4 | +1.84% | yes | 4,4 | +1.84% | yes | 1,2 | -0.03% | +0.03% | 0.23 |
