# Collaborative filtering (ALS-style matrix factorisation) on a synthetic user-item graph

Ratings form a bipartite user-item graph (Zipf item popularity, alpha 1.0; Zipf user activity, alpha 0.6; ids randomly
permuted). Each iteration has two gather kernels:

- **K1 `update_users`**: one warp per user. For each rating, read `item_idx[e]` and `value[e]` (CSR by user) and gather
  the item's factor row; then write the user's factor row. Item factors: 8,192 x 32 floats = 1 MiB (fits in L2).
- **K2 `update_items`**: one warp per item, the same over the item's ratings (CSC by item), gathering user factor rows;
  then write the item's factor row. User factors: 262,144 x 32 floats = 32 MiB (bigger than L2).

**Prediction, written before the first run:** K1 picks fewer CTC ways than K2; the per-kernel oracle beats best fixed;
the flush-only control does not reproduce the gain.

Generate (about 5 s, about 17 MB; deterministic, so not committed) and run:

```bash
python3 workloads/cf/gen_cf_trace.py                       # writes workloads/cf/cf.npz
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/cf/cf.npz \
  --iters 12 --jobs 2 --reverse-check --out simulator/results/cf
```

**Model.** Each warp instruction touches one 128-byte line (broadcast index/value reads, coalesced 32-float factor
rows); resident warps run in waves of 2,048, in lockstep within a wave; no L1, shared memory or SM scheduling; only
the memory accesses of the least-squares update are modelled. Factors are read by id, so every iteration issues the
same addresses and the trace is static. This is a model trace, not an NVBit capture.
