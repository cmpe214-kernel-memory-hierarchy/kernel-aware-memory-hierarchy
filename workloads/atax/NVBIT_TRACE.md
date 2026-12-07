# ATAX: real-GPU NVBit trace

This trace records the two ATAX kernels on a real GPU with NVBit, to check the ATAX model trace
(`gen_atax_trace.py`) against hardware, as was done for SpMV and Jacobi.

## Files

| File | What it is |
|---|---|
| `atax.cu` | CUDA program with the two ATAX kernels (`atax_kernel1` = K1, `atax_kernel2` = K2), same as the model |
| `atax_nvbit20.npz` | converted trace: N = 2080, 20 iterations |
| `atax_nvbit20.metadata.json` | converter metadata (kernel launches, record counts) |
| `../../tools/nvbit/nvbit-1.7.6-simulator.patch` | the simulator patch, adjusted for NVBit 1.7.6 |
| `../../simulator/results/atax_nvbit/` | simulator results for this trace (`run.log`, `summary.json`, ...) |

## How it was captured (Google Colab, Tesla T4)

NVBit 1.8.1 fails on Colab with `CUDA_ERROR_INVALID_SOURCE` (Colab's driver supports CUDA 13.0; NVBit 1.8
uses CUDA 13.2 headers). NVBit 1.7.6 works. The 1.7.6 patch is the same as the 1.8.1 patch without the
CMake change, because 1.7.6 builds with a Makefile.

```bash
wget https://github.com/NVlabs/NVBit/releases/download/v1.7.6/nvbit-Linux-x86_64-1.7.6.tar.bz2
mkdir -p nvbit_176 && tar -xjf nvbit-Linux-x86_64-1.7.6.tar.bz2 -C nvbit_176
patch -d nvbit_176/nvbit_release_x86_64 -p1 < tools/nvbit/nvbit-1.7.6-simulator.patch
make -C nvbit_176/nvbit_release_x86_64/tools/mem_trace -j2

nvcc -O2 -lineinfo -std=c++14 -cudart shared -arch=sm_75 workloads/atax/atax.cu -o atax
CUDA_INJECTION64_PATH=nvbit_176/nvbit_release_x86_64/tools/mem_trace/mem_trace.so \
  ./atax 2080 20 > atax_nvbit20.log 2>&1          # 11 GB text log, about 4.5 minutes

python3 tools/nvbit/convert_nvbit_trace.py --input atax_nvbit20.log --out atax_nvbit20.npz \
  --k1-pattern atax_kernel1 --k2-pattern atax_kernel2 --expect-iterations 20
```

## How to run it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/atax/atax_nvbit20.npz \
  --iters 20 --jobs 1 --no-dedupe --reverse-check --out simulator/results/atax_nvbit
```

`--no-dedupe` is required for NVBit traces: the converter already coalesces accesses within each warp instruction.

## Accesses per iteration: model vs NVBit

| Kernel | Model trace | NVBit trace | Difference |
|---|---:|---:|---:|
| K1 | 4,732,000 | 4,596,865 | -2.9% |
| K2 | 540,800 | 405,665 | -25% |

The model assumes `tmp[i]` and `y[j]` are read and written in memory at every loop step. The compiled
code appears to keep them in registers and write them once, so the real trace has fewer accesses.

## Result (baseline configuration, steady state, iterations 5-20)

| Policy | (K1,K2) | DRAM MB | vs best fixed |
|---|---|---:|---:|
| Fixed-0 | 0,0 | 962.05 | +11.05% |
| Fixed-1 | 1,1 | 879.17 | +1.48% |
| Fixed-2 | 2,2 | 873.53 | +0.83% |
| Fixed-4 (paper) = best fixed | 4,4 | 866.33 | 0.00% |
| Per-kernel oracle | 4,2 | 865.62 | -0.08% |
| Flush-only control | 2* | 873.85 | +0.87% |
| Ours-SWP | 4,2 | 865.62 | -0.08% |

- Ours, Ours-SW and Ours-SWP all pick (4,2), the same as the oracle, in both forward and reverse order.
- The flush-only control shows no gain, so the small gain is not an L2 artifact.
- Accounting checks passed on every kernel run and policy.

## Comparison with the model trace

The conclusion matches the model trace: ATAX gains almost nothing from a per-kernel split (under 0.2%),
the policy matches the oracle and is order-independent, and the control shows no artifact.

The chosen sizes differ. The model's best fixed is (1,1) and its oracle (0,1); the NVBit trace's best fixed
is (4,4) and its oracle (4,2). With real addresses, K1's traffic falls as tag ways are added
(485.46 MB at 0 ways to 470.46 MB at 4 ways); in the model it was nearly flat. Likely causes: real warp
interleaving across SMs, register use for `tmp`/`y`, and `--no-dedupe` (the model run used the simulator's
default de-duplication).
