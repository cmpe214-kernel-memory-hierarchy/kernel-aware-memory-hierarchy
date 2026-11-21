# CSR SpMV workload

This workload intentionally pairs two different access patterns:

- **K1 `spmv_kernel`** reads CSR row offsets, contiguous column/value arrays, and irregular elements of `x`, then writes `y`.
- **K2 `vector_update`** performs the streaming update `x = 0.1*x + 0.9*y`.

The deterministic synthetic matrix has a fixed number of nonzeros per row. Every row contains its diagonal and seeded, unique irregular columns. Python and CUDA use the same explicit 32-bit linear-congruential generator, so they construct the exact same matrix without committing a separate matrix input.

Generate and simulate the default trace:

```bash
python3 workloads/spmv/gen_spmv_trace.py
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py \
  --trace workloads/spmv/spmv_32768.npz \
  --iters 12 --jobs 1 --reverse-check \
  --out simulator/results/spmv_32768
```

If CUDA is available:

```bash
nvcc -O2 -std=c++14 workloads/spmv/spmv_csr.cu -o /tmp/spmv_csr
/tmp/spmv_csr 32768 16 12
```

The trace models warp-coalesced 128-byte references. It does not reproduce exact SASS ordering, SM scheduling, cache-line requests from partially active warps, or L1 behavior.
