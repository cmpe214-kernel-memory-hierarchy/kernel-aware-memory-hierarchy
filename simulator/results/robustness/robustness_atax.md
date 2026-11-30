Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| atax | baseline | 1<2<4<0 | 1,1 | 874.75 | 0,1 | -0.18% | 0,1 | -0.19% | yes | 0,1 | -0.19% | yes | 0,1 | -0.19% | yes | 0,1 | -0.19% | +9.75% | 0.01 |
| atax | dc-25% | 1<4<2<0 | 1,1 | 869.25 | 4,1 | -0.19% | 4,1 | -0.20% | yes | 4,1 | -0.19% | yes | 4,1 | -0.19% | yes | 4,1 | -0.19% | +0.06% | 0.00 |
| atax | dc-50% | 1<2<4<0 | 1,1 | 815.06 | 0,1 | -0.11% | 0,1 | -0.13% | yes | 0,1 | -0.12% | yes | 0,1 | -0.12% | yes | 0,1 | -0.12% | +9.73% | 0.01 |
| atax | write-fetch | 1<2<4<0 | 1,1 | 874.75 | 0,1 | -0.18% | 0,1 | -0.19% | yes | 0,1 | -0.19% | yes | 0,1 | -0.19% | yes | 0,1 | -0.19% | +9.75% | 0.01 |
| atax | L2-2MiB | 4<2<1<0 | 4,4 | 890.22 | 4,1 | -0.04% | 4,1 | -0.04% | yes | 4,1 | -0.04% | yes | 4,1 | -0.04% | yes | 4,1 | -0.04% | +0.29% | 0.01 |
| atax | L2-8MiB | 1<2<4<0 | 1,1 | 850.33 | 0,1 | -0.48% | 0,1 | -0.50% | yes | 0,1 | -0.50% | yes | 0,1 | -0.50% | yes | 0,1 | -0.50% | +8.90% | 0.01 |
