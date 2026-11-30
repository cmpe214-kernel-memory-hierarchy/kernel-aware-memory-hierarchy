Steady-state DRAM traffic; percentages are relative to Best fixed in the same row.
fixed_rank lists the fixed CTC sizes from least to most traffic.

| workload | config | fixed_rank_best_to_worst | best_fixed | best_fixed_MB | ours_pick | ours_vs_bf | rev_pick | rev_vs_bf | fwd_rev_same | sw_pick | sw_vs_bf | sw_fwd_rev_same | swp_pick | swp_vs_bf | swp_fwd_rev_same | oracle | oracle_vs_bf | flush_control_vs_bf | end_flush_MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| spmv | baseline | 2<1<4<0 | 2,2 | 50.84 | 2,0 | +0.15% | 2,0 | +0.13% | yes | 2,0 | +0.13% | yes | 1,4 | -62.27% | yes | 0,2 | -75.02% | -77.90% | 0.06 |
| spmv | dc-25% | 2<1<4<0 | 2,2 | 50.83 | 2,0 | +0.16% | 2,0 | +0.15% | yes | 2,0 | +0.15% | yes | 1,4 | -63.10% | yes | 0,2 | -77.34% | -81.04% | 0.06 |
| spmv | dc-50% | 2<1<4<0 | 2,2 | 50.30 | 4,0 | +0.43% | 4,0 | +0.28% | yes | 4,0 | +0.41% | yes | 1,4 | -67.11% | yes | 0,2 | -78.28% | -80.92% | 0.05 |
| spmv | write-fetch | 1<2<4<0 | 1,1 | 50.86 | 1,0 | +0.50% | 1,0 | +0.48% | yes | 1,0 | +0.54% | yes | 1,4 | -62.28% | yes | 0,2 | -75.03% | -77.91% | 0.06 |
| spmv | L2-2MiB | 1<2<4<0 | 1,1 | 51.48 | 1,1 | +0.01% | 1,1 | +0.01% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% | yes | 1,1 | +0.00% |  | 0.00 |
| spmv | L2-4.5MiB | 0<1<2<4 | 0,0 | 0.00 | 0,0 | n/a (0 MB) | 0,0 | n/a (0 MB) | yes | 0,0 | n/a (0 MB) | yes | 0,0 | n/a (0 MB) | yes | 0,0 | n/a (0 MB) |  | 0.06 |
