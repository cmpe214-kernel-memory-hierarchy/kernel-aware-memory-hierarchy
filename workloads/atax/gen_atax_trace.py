#!/usr/bin/env python3
"""Generate a model-based, warp-coalesced trace for Polybench ATAX (y = A^T (A x)).

The two kernels follow PolyBench/GPU atax.cu (256-thread blocks):

  K1 atax_kernel1: thread i walks row i:     tmp[i] += A[i*N + j] * x[j]   (j = 0..N-1)
  K2 atax_kernel2: thread j walks column j:  y[j]   += A[i*N + j] * tmp[i] (i = 0..N-1)

In K1 the 32 threads of a warp read 32 different rows, so every A access touches
32 different 128-byte lines (uncoalesced, 8 KiB stride for N = 2048). In K2 the
threads read 32 consecutive elements of one row, so every A access is one line
(coalesced). Same matrix, opposite access patterns.

Model assumptions (as in the other model traces):
- each instruction's addresses are coalesced to distinct 128-byte lines, in order;
- all warps of a kernel run in lockstep: for each loop step, every warp issues its
  accesses in warp order (N/32 warps; 64 for N = 2048, i.e. 8 blocks);
- tmp[i] and y[j] are read and written every loop step, as the PolyBench code does
  (no register promotion), and x[j] / tmp[i] are warp-wide broadcasts (one line);
- the host normalises y into x between iterations (power iteration), so every
  iteration issues the same accesses and the trace is static (one iteration, which
  the simulator repeats for --iters).
No L1, shared memory or SM scheduling is modelled.

Matrix size: the default N = 2080 (16.5 MiB) rather than 2048. With N = 2048 a row is
exactly 64 cache lines, so K1's 32 rows per warp (and all 2048 rows of a column) map to
only 32 sets of the simulator's modulo-indexed L2 and thrash; real GPUs hash L2 set
indices, so that conflict would be a simulator artifact. N = 2080 gives a 65-line row
stride, which spreads over all sets.
"""

import argparse
from pathlib import Path

import numpy as np

LINE_BYTES = 128
ELEMENT_BYTES = 4
WARP_SIZE = 32
ALLOC_ALIGN = 4096


def align_up(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def allocate_bases(n):
    a = 0x10000000
    x = a + align_up(n * n * ELEMENT_BYTES, ALLOC_ALIGN)
    tmp = x + align_up(n * ELEMENT_BYTES, ALLOC_ALIGN)
    y = tmp + align_up(n * ELEMENT_BYTES, ALLOC_ALIGN)
    return a, x, tmp, y


def line(addr):
    return (np.asarray(addr, dtype=np.int64) // LINE_BYTES) * LINE_BYTES


def build_iteration(n):
    """Return (k1_addr, k1_wr, k2_addr, k2_wr) for one ATAX iteration."""
    if n % WARP_SIZE:
        raise ValueError("n must be a multiple of 32")
    a, x, tmp, y = allocate_bases(n)
    warps = n // WARP_SIZE
    lanes = np.arange(WARP_SIZE, dtype=np.int64)
    warp_ids = np.arange(warps, dtype=np.int64)

    # ---- K1: per loop step j, every warp w (rows 32w..32w+31) issues, in order:
    #   read  A[i*n + j]   for its 32 rows  -> 32 lines
    #   read  x[j]                          -> 1 line (broadcast)
    #   read  tmp[i]                        -> 1 line (32 consecutive floats)
    #   write tmp[i]                        -> 1 line
    per_warp_k1 = WARP_SIZE + 3
    rows = warp_ids[:, None] * WARP_SIZE + lanes[None, :]                  # (warps, 32)
    k1 = np.empty((n, warps, per_warp_k1), dtype=np.int64)
    k1w = np.zeros((n, warps, per_warp_k1), dtype=np.uint8)
    j = np.arange(n, dtype=np.int64)
    k1[:, :, :WARP_SIZE] = line(a + (rows[None, :, :] * n + j[:, None, None]) * ELEMENT_BYTES)
    k1[:, :, WARP_SIZE] = line(x + j * ELEMENT_BYTES)[:, None]
    tmp_line = line(tmp + warp_ids * WARP_SIZE * ELEMENT_BYTES)            # (warps,)
    k1[:, :, WARP_SIZE + 1] = tmp_line[None, :]
    k1[:, :, WARP_SIZE + 2] = tmp_line[None, :]
    k1w[:, :, WARP_SIZE + 2] = 1

    # ---- K2: per loop step i, every warp w (columns 32w..32w+31) issues, in order:
    #   read  A[i*n + j]   for its 32 columns -> 1 line
    #   read  tmp[i]                          -> 1 line (broadcast)
    #   read  y[j]                            -> 1 line
    #   write y[j]                            -> 1 line
    i = np.arange(n, dtype=np.int64)
    k2 = np.empty((n, warps, 4), dtype=np.int64)
    k2w = np.zeros((n, warps, 4), dtype=np.uint8)
    k2[:, :, 0] = line(a + (i[:, None] * n + warp_ids[None, :] * WARP_SIZE) * ELEMENT_BYTES)
    k2[:, :, 1] = line(tmp + i * ELEMENT_BYTES)[:, None]
    y_line = line(y + warp_ids * WARP_SIZE * ELEMENT_BYTES)
    k2[:, :, 2] = y_line[None, :]
    k2[:, :, 3] = y_line[None, :]
    k2w[:, :, 3] = 1

    return (k1.ravel().astype(np.uint64), k1w.ravel(), k2.ravel().astype(np.uint64), k2w.ravel())


def validate(arrays, n):
    k1a, k1w, k2a, k2w = arrays
    warps = n // WARP_SIZE
    assert len(k1a) == len(k1w) == n * warps * (WARP_SIZE + 3)
    assert len(k2a) == len(k2w) == n * warps * 4
    for addr in (k1a, k2a):
        assert addr.dtype == np.uint64 and not np.any(addr % LINE_BYTES)
    a, _, _, _ = allocate_bases(n)
    a_end = a + n * n * ELEMENT_BYTES
    in_a1 = (k1a >= a) & (k1a < a_end)
    in_a2 = (k2a >= a) & (k2a < a_end)
    # every line of A is read by both kernels
    total_lines = n * n * ELEMENT_BYTES // LINE_BYTES
    assert len(np.unique(k1a[in_a1])) == total_lines
    assert len(np.unique(k2a[in_a2])) == total_lines
    # K2 reads each A line exactly once; K1 reads each A line once per element in it
    assert int(in_a2.sum()) == total_lines
    assert int(in_a1.sum()) == total_lines * (LINE_BYTES // ELEMENT_BYTES)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=2080, help="matrix dimension (N x N floats, multiple of 32)")
    ap.add_argument("--out", type=Path, default=None, help="default: atax_<n>.npz next to this script")
    args = ap.parse_args()

    if args.out is None:
        args.out = Path(__file__).with_name("atax_%d.npz" % args.n)
    arrays = build_iteration(args.n)
    validate(arrays, args.n)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, k1_addr=arrays[0], k1_wr=arrays[1], k2_addr=arrays[2], k2_wr=arrays[3])
    mib = args.n * args.n * ELEMENT_BYTES / 2 ** 20
    print(f"matrix={args.n}x{args.n} ({mib:.0f} MiB) static trace (one iteration, repeated by --iters)")
    print(f"K1 accesses/iteration={len(arrays[0])}  K2 accesses/iteration={len(arrays[2])}")
    print(f"wrote={args.out} ({args.out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
