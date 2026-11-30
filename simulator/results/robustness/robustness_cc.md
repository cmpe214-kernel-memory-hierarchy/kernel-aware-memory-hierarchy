Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cc | baseline | 1<2<4<0 | 1,1 | 19600.48 | 1,1 | -0.00% | 1,1 | -0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 2.09 |
| cc | dc-25% | 1<2<4<0 | 1,1 | 21600.31 | 1,1 | -0.00% | 1,1 | -0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 2.08 |
| cc | dc-50% | 1<2<4<0 | 1,1 | 18193.13 | 1,1 | -0.00% | 1,1 | -0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 2.10 |
| cc | write-fetch | 1<2<4<0 | 1,1 | 19794.48 | 1,1 | -0.00% | 1,1 | -0.00% | yes | 1,1 | +0.00% | yes | 1,4 | -0.01% | yes | 1,4 | -0.01% | +0.00% | 2.06 |
| cc | L2-2MiB | 1<2<4<0 | 1,1 | 23645.24 | 1,1 | -0.00% | 1,1 | -0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 1.06 |
| cc | L2-8MiB | 1<2<4<0 | 1,1 | 13609.92 | 1,1 | -0.01% | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 4.15 |
