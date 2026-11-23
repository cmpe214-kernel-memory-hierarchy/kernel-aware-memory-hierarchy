Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jacobi | baseline | 2<4<1<0 | 2,2 | 80.54 | 2,1 | +0.14% | 1,2 | +0.78% | NO | 4,4 | +0.10% | yes | 4,4 | +0.10% | yes | 2,2 | +0.00% |  | 0.00 |
| jacobi | dc-25% | 4<2<1<0 | 4,4 | 100.41 | 4,4 | +0.00% | 4,4 | -0.00% | yes | 4,4 | +0.00% | yes | 4,4 | +0.00% | yes | 4,4 | +0.00% |  | 0.00 |
| jacobi | dc-50% | 4<2<1<0 | 4,4 | 82.12 | 4,4 | +0.00% | 2,2 | -0.02% | NO | 4,4 | +0.00% | yes | 4,4 | +0.00% | yes | 4,4 | +0.00% |  | 0.01 |
| jacobi | write-fetch | 2<1<4<0 | 2,2 | 110.29 | 2,2 | +0.00% | 2,2 | -0.01% | yes | 2,2 | +0.00% | yes | 2,2 | +0.00% | yes | 2,2 | +0.00% |  | 0.00 |
| jacobi | L2-2MiB | 4<2<1<0 | 4,4 | 80.54 | 2,1 | +0.14% | 4,2 | +0.01% | NO | 4,4 | +0.00% | yes | 4,4 | +0.00% | yes | 4,4 | +0.00% |  | 0.00 |
