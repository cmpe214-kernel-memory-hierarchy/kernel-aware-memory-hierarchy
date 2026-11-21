# 2-D Jacobi workload

This workload compares two kernels with regular access patterns:

- **K1 `jacobi_step`** reads the four neighbors of each interior grid point and writes the other ping-pong grid.
- **K2 `residual_kernel`** streams through both grids, performs a block reduction, and atomically adds one partial result per block.

The model trace uses the same `32 x 8` CUDA block geometry as `jacobi2d.cu`. Each warp corresponds to one grid row. Memory references from each modeled instruction are coalesced to distinct 128-byte cache lines while preserving instruction order. Grid pointers swap after each iteration, so the NPZ uses the simulator's dynamic object-array format.

Generate the default trace from the repository root:

```bash
python3 workloads/jacobi/gen_jacobi_trace.py
```

Run it through the simulator:

```bash
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/jacobi/jacobi_768.npz \
  --iters 12 --jobs 1 --reverse-check \
  --out simulator/results/jacobi_768
```

If CUDA is available, build and check the reference workload:

```bash
nvcc -O2 -std=c++14 workloads/jacobi/jacobi2d.cu -o /tmp/jacobi2d
/tmp/jacobi2d 768 12
```

The trace is a model of memory traffic, not a captured NVBit trace. It does not model exact SM scheduling, L1 behavior, shared-memory reduction traffic, or instruction-level interleaving between warps.
