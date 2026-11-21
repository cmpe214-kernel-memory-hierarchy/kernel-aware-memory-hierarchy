# NVBit hardware-trace workflow

This directory converts real GPU global-memory references into the NPZ format consumed by `simulator/ctcsim.py`.

It targets official NVBit 1.8.1. That release supports CUDA 12+, driver versions through 595, and SM 12.1, which covers the RTX 5090 (SM 12.0).

## Why the stock tracer is patched

The stock `mem_trace` example prints addresses for several memory spaces, does not print the active-lane mask, and leaves read/write classification implicit in the SASS opcode. The included patch:

- keeps global, generic, and global-to-shared references only;
- prints an explicit `R` or `W` flag;
- prints the active-lane mask so predicated-off lanes are ignored;
- lowers the standalone example's CMake requirement to Ubuntu 24.04's CMake 3.28.

NVBit itself is not committed to this repository. Download it from NVIDIA's official GitHub release.

## 1. Download and build the tracer

```bash
cd /tmp
curl -L --fail -o nvbit-1.8.1.tar.bz2 \
  https://github.com/NVlabs/NVBit/releases/download/v1.8.1/nvbit-Linux-x86_64-1.8.1.tar.bz2

mkdir -p nvbit-1.8.1
tar -xjf nvbit-1.8.1.tar.bz2 -C nvbit-1.8.1 --strip-components=1

cd /home/Shrivaikunth/Downloads/CMPE214KernelProject/kernel-aware-memory-hierarchy
patch -d /tmp/nvbit-1.8.1 -p1 < tools/nvbit/nvbit-1.8.1-simulator.patch

cmake -S /tmp/nvbit-1.8.1/tools/mem_trace \
  -B /tmp/nvbit-1.8.1/tools/mem_trace/build \
  -DNVBIT_TOOL_CUDA_ARCHITECTURES=120
cmake --build /tmp/nvbit-1.8.1/tools/mem_trace/build -j2
```

## 2. Build dynamically linked CUDA workloads

```bash
nvcc -O2 -lineinfo -std=c++14 -cudart shared \
  workloads/jacobi/jacobi2d.cu -o /tmp/jacobi2d

nvcc -O2 -lineinfo -std=c++14 -cudart shared \
  workloads/spmv/spmv_csr.cu -o /tmp/spmv_csr
```

Verify both programs without instrumentation first.

## 3. Capture a small validation trace

NVBit memory tracing is slow and text output is large. Start with small inputs:

```bash
export PATH=/usr/local/cuda/bin:$PATH
export NVBIT_TOOL=/tmp/nvbit-1.8.1/tools/mem_trace/build/mem_trace.so

LD_PRELOAD="$NVBIT_TOOL" /tmp/jacobi2d 128 4 \
  > /tmp/jacobi_nvbit.log 2>&1

LD_PRELOAD="$NVBIT_TOOL" /tmp/spmv_csr 1024 16 4 \
  > /tmp/spmv_nvbit.log 2>&1
```

Do not run Nsight Compute, Nsight Systems, or another injection tool at the same time.

## 4. Convert to simulator NPZ

```bash
python3 tools/nvbit/convert_nvbit_trace.py \
  --input /tmp/jacobi_nvbit.log \
  --out /tmp/jacobi_nvbit.npz \
  --workload jacobi \
  --expect-iterations 4

python3 tools/nvbit/convert_nvbit_trace.py \
  --input /tmp/spmv_nvbit.log \
  --out /tmp/spmv_nvbit.npz \
  --workload spmv \
  --expect-iterations 4
```

The converter maps each warp memory instruction to its distinct 128-byte lines, preserves received instruction order, and writes a metadata JSON sidecar.

## 5. Simulate

Use `--no-dedupe`. The converter already coalesces within each warp instruction; the simulator's default deduplication would otherwise merge accesses across instruction boundaries.

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace /tmp/jacobi_nvbit.npz --iters 4 --jobs 1 \
  --no-dedupe --reverse-check --out /tmp/jacobi_nvbit_results

env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace /tmp/spmv_nvbit.npz --iters 4 --jobs 1 \
  --no-dedupe --reverse-check --out /tmp/spmv_nvbit_results
```

Four iterations only validate the pipeline; there is no post-trial steady-state window. For policy comparison, capture at least 12 iterations using inputs whose combined arrays exceed the 4-MiB L2. Check available disk space first because text traces can be several gigabytes.

## Kernel mapping

| Workload | K1 | K2 |
|---|---|---|
| Jacobi | `jacobi_step` | `residual_kernel` |
| SpMV | `spmv_kernel` | `vector_update` |

The resulting policy comparison is still a simulator result, but it is driven by hardware-captured RTX 5090 addresses rather than a Python-generated access model.
