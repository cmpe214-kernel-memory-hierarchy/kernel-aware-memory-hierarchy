# SpMV: real-GPU NVBit trace (recaptured)

The original SpMV NVBit result (`simulator/results/spmv/`, RTX 5090, NVBit 1.8.1) was run before Ours-SWP existed,
and its raw trace is not in the repository. This trace recaptures the same program and input on Colab so that
Ours-SWP and the flush-only control can be run on real-GPU data. The original result folders
(`simulator/results/spmv/`, `simulator/results/spmv_nvbit_control/`) are kept as history.

## Files

| File | What it is |
|---|---|
| `spmv_csr.cu` | CUDA program: `spmv_kernel` (K1) and `vector_update` (K2) |
| `spmv_nvbit.npz` | converted trace: 32,768 rows, 16 non-zeros per row, 12 iterations |
| `spmv_nvbit.metadata.json` | converter metadata (if present) |
| `../../simulator/results/spmv_nvbit/` | simulator results for this trace |

## How it was captured (Google Colab, Tesla T4, NVBit 1.7.6)

Same NVBit setup as `workloads/atax/NVBIT_TRACE.md`.

```bash
nvcc -O2 -lineinfo -std=c++14 -cudart shared -arch=sm_75 workloads/spmv/spmv_csr.cu -o spmv_csr
./spmv_csr 32768 16 12     # rows=32768 nnz=524288 iterations=12 checksum=32768.000000000
CUDA_INJECTION64_PATH=nvbit_176/nvbit_release_x86_64/tools/mem_trace/mem_trace.so \
  ./spmv_csr 32768 16 12 > spmv_nvbit.log 2>&1                   # 458 MB
python3 tools/nvbit/convert_nvbit_trace.py --input spmv_nvbit.log --out spmv_nvbit.npz \
  --workload spmv --expect-iterations 12
```

Accesses per iteration: K1 1,001,783 and K2 3,072, the same as the original RTX 5090 capture.

## How to run it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/spmv/spmv_nvbit.npz \
  --iters 12 --jobs 1 --no-dedupe --reverse-check --out simulator/results/spmv_nvbit
```

## Result (baseline configuration, steady state, iterations 5-12)

| Policy | (K1,K2) | DRAM MB | vs best fixed |
|---|---|---:|---:|
| Fixed-0 = best fixed | 0,0 | 42.69 | 0.00% |
| Fixed-1 | 1,1 | 43.90 | +2.82% |
| Fixed-2 | 2,2 | 48.61 | +13.85% |
| Fixed-4 (paper) | 4,4 | 51.67 | +21.02% |
| Per-kernel oracle | 0,1 | 35.71 | -16.37% |
| Flush-only control | 0* | 33.00 | -22.71% |
| Ours-SWP | 1,4 | 39.05 | -8.53% |

- Ours-SWP picks (1,4) in both forward and reverse order.
- Accounting checks passed on every kernel run and policy.

## What it shows

- **The gain is the L2 capacity-cliff artifact, not a tag-cache gain.** The flush-only control, which adds no
  tag-cache ways and only flushes L2 data ways, saves more (-22.71%) than the oracle (-16.37%). This confirms the
  model-trace finding and Shri's original NVBit control on real-GPU data with the current policies.
- Ours-SWP picks (1,4), not the oracle's (0,1), and gets about half of the artifact gain, as in the model trace.
- In the figures SpMV is drawn hatched and labeled "cache-size effect" for this reason.
