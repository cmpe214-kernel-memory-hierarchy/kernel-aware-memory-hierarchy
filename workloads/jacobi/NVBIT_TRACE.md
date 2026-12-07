# Jacobi: real-GPU NVBit trace (recaptured)

The original Jacobi NVBit result (`simulator/results/jacobi/`, RTX 5090, NVBit 1.8.1) was run before Ours-SWP
existed, and its raw trace is not in the repository. This trace recaptures the same program and input on Colab
so that Ours-SWP and the controls can be run on real-GPU data. The original result folder is kept as history.

## Files

| File | What it is |
|---|---|
| `jacobi2d.cu` | CUDA program: `jacobi_step` (K1) and `residual_kernel` (K2) |
| `jacobi_nvbit.npz` | converted trace: 768 x 768 grid, 12 iterations |
| `jacobi_nvbit.metadata.json` | converter metadata (if present) |
| `../../simulator/results/jacobi_nvbit/` | simulator results for this trace |

## How it was captured (Google Colab, Tesla T4, NVBit 1.7.6)

Same NVBit setup as `workloads/atax/NVBIT_TRACE.md`.

```bash
nvcc -O2 -lineinfo -std=c++14 -cudart shared -arch=sm_75 workloads/jacobi/jacobi2d.cu -o jacobi2d
./jacobi2d 768 12          # grid=768x768 iterations=12 residual_l1=245.982284546
CUDA_INJECTION64_PATH=nvbit_176/nvbit_release_x86_64/tools/mem_trace/mem_trace.so \
  ./jacobi2d 768 12 > jacobi_nvbit.log 2>&1                      # 1.1 GB
python3 tools/nvbit/convert_nvbit_trace.py --input jacobi_nvbit.log --out jacobi_nvbit.npz \
  --workload jacobi --expect-iterations 12
```

Accesses per iteration: K1 127,156 and K2 39,168, the same as the original RTX 5090 capture.

## How to run it

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/jacobi/jacobi_nvbit.npz \
  --iters 12 --jobs 1 --no-dedupe --reverse-check --out simulator/results/jacobi_nvbit
```

## Result (baseline configuration, steady state, iterations 5-12)

| Policy | (K1,K2) | DRAM MB | vs best fixed |
|---|---|---:|---:|
| Fixed-0 | 0,0 | 102.56 | +27.32% |
| Fixed-1 | 1,1 | 83.95 | +4.22% |
| Fixed-2 | 2,2 | 81.28 | +0.91% |
| Fixed-4 (paper) = best fixed | 4,4 | 80.55 | 0.00% |
| Per-kernel oracle | 4,4 | 80.55 | 0.00% |
| Ours-SWP | 4,4 | 80.55 | 0.00% |

- Ours-SWP picks (4,4), the same as the oracle, in both forward and reverse order.
- Accounting checks passed on every kernel run and policy.

## What it shows

- **No per-kernel gain:** one size, (4,4), is best for both kernels, so the oracle equals the best single size.
- **The paper's 4-way setting is already the best size here,** so Ours-SWP matches it (0% vs the paper).
- The model trace reached the same conclusion (no per-kernel gain).
