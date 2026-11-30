# Connected components (label propagation) on an R-MAT graph

A graph workload on a synthetic Graph500-style R-MAT graph (a, b, c = 0.57, 0.19, 0.19; vertex ids randomly permuted),
so it does not reuse the web-Google graph of PageRank and BFS.

- **K1 `cc_propagate`** (one thread per vertex): reads `row_ptr[v]`, `row_ptr[v+1]` and `label[v]`, then for every
  neighbour reads `col[e]` and gathers `label[col[e]]`; writes `label_new[v]`.
- **K2 `cc_update`**: reads `label[v]` and `label_new[v]`, writes `label[v]`, and sets a `changed` flag once per warp.

Label propagation reads labels by neighbour id, not by label value, so every iteration issues the same addresses and the
trace is static (one iteration, repeated with `--iters`). The generator also runs the algorithm and prints how many
iterations it needs to converge.

Generate (scale 21: 2,097,152 vertices, about 16.4 M directed edges; about 30 s, about 80 MB) and run:

```bash
python3 workloads/cc/gen_cc_trace.py                      # writes workloads/cc/cc_rmat21.npz
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/cc/cc_rmat21.npz \
  --iters 12 --jobs 2 --reverse-check --out simulator/results/cc_rmat21
```

The trace is generated, not committed (it is deterministic for a given `--scale`, `--edge-factor` and `--seed`).

**Model.** Each warp instruction's addresses are coalesced to distinct 128-byte lines; warps run in lockstep, step by
step (for each neighbour index, every warp with a vertex of that degree or more issues its accesses, in warp order);
no L1, shared memory or SM scheduling. This is a model trace, not an NVBit capture.
