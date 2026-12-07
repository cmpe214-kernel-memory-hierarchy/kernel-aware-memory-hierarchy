# SSSP workload

Pull-style single-source shortest paths (Bellman-Ford) on the web-Google graph, in the style of
Pannotia's SSSP (a min-plus SpMV kernel followed by a vector update). This workload has only a
real-GPU (NVBit) trace; there is no model trace.

| Kernel | What it does | Memory pattern |
|---|---|---|
| K1 `sssp_relax_kernel` | for each vertex v, min over incoming edges of `dist[u] + weight[e]` | reads `row_ptr`, `col`, `weight` and `dist[u]` all over the graph |
| K2 `sssp_update_kernel` | copies `dist_new[v]` into `dist[v]` when it changed, sets a flag | streams `dist_new` and `dist` |

## Files

| File | What it is |
|---|---|
| `sssp.cu` | CUDA program with the two kernels |
| `sssp_nvbit.metadata.json` | converter metadata for the NVBit trace |
| `NVBIT_TRACE.md` | how the trace was captured, and the results |
| `sssp_nvbit.npz` | the NVBit trace (337 MB). **Not in git** (over GitHub's 100 MB limit); stored in the team Google Drive, folder `Colab Notebooks/214 project Kernel Aware Dynamic Memory Hierarchy/SSSP` |

To run the simulator, copy `sssp_nvbit.npz` from Drive into this folder first.
