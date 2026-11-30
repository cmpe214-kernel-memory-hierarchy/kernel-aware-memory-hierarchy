Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cf | baseline | 2<1<4<0 | 2,2 | 2900.37 | 2,4 | -0.08% | 2,4 | -0.08% | yes | 2,4 | -0.08% | yes | 2,4 | -0.08% | yes | 2,4 | -0.08% | +0.07% | 0.06 |
| cf | dc-25% | 2<1<4<0 | 2,2 | 3204.98 | 2,4 | -0.04% | 2,4 | -0.04% | yes | 2,4 | -0.04% | yes | 2,4 | -0.04% | yes | 2,4 | -0.04% | +0.07% | 0.05 |
| cf | dc-50% | 2<1<4<0 | 2,2 | 2719.84 | 1,2 | -0.00% | 1,2 | -0.00% | yes | 1,2 | -0.00% | yes | 1,2 | -0.00% | yes | 1,2 | -0.00% | +0.18% | 0.02 |
| cf | write-fetch | 2<4<1<0 | 2,2 | 3566.84 | 1,4 | -0.10% | 1,4 | -0.10% | yes | 1,4 | -0.10% | yes | 1,4 | -0.10% | yes | 1,4 | -0.10% | +0.16% | 0.31 |
| cf | L2-2MiB | 2<4<1<0 | 2,2 | 3179.97 | 2,4 | -0.44% | 2,4 | -0.44% | yes | 2,4 | -0.44% | yes | 2,4 | -0.44% | yes | 2,4 | -0.44% | +0.03% | 0.06 |
| cf | L2-8MiB | 1<2<4<0 | 1,1 | 2558.39 | 1,1 | -0.00% | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 0.02 |
