# ATAX workload (PolyBench, y = A^T (A x))

Two kernels with opposite access patterns over the same matrix, following PolyBench/GPU `atax.cu`
(256-thread blocks):

- **K1 `atax_kernel1`** computes `tmp = A x`: thread `i` walks row `i`, so the 32 threads of a warp read 32 different
  rows. Every access to `A` touches 32 different 128-byte lines (uncoalesced).
- **K2 `atax_kernel2`** computes `y = A^T tmp`: thread `j` walks column `j`, so a warp reads 32 consecutive elements of
  one row. Every access to `A` is one line (coalesced).

The host normalises `y` into `x` between iterations (power iteration), so every iteration issues the same accesses and
the trace is static: one iteration, repeated by the simulator's `--iters`.

Generate the trace (about 10 s, 1.2 MB) and run it:

```bash
python3 workloads/atax/gen_atax_trace.py                    # writes workloads/atax/atax_2080.npz
env -u LD_LIBRARY_PATH python3 simulator/ctcsim.py --trace workloads/atax/atax_2080.npz \
  --iters 20 --jobs 2 --reverse-check --out simulator/results/atax_2080
```

**Matrix size.** The default is N = 2080 (16.5 MiB), not 2048. With N = 2048 a row is exactly 64 cache lines, so all
rows of a column map to 32 sets of the simulator's modulo-indexed L2 and K1 thrashes (each line of `A` is fetched 32
times). Real GPUs hash L2 set indices, so that would be a simulator artifact; a 65-line row stride (N = 2080) spreads
over all sets.

**Model.** Each instruction's addresses are coalesced to distinct 128-byte lines in order; all warps of a kernel run in
lockstep (for each loop step, every warp issues its accesses in warp order); `tmp[i]` and `y[j]` are read and written
every loop step as in the PolyBench code; `x[j]` and `tmp[i]` are warp-wide broadcasts. No L1, shared memory or SM
scheduling is modelled. This is a model trace, not an NVBit capture.
