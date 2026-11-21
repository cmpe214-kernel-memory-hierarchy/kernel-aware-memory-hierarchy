#!/usr/bin/env python3
"""Generate a model-based, warp-coalesced trace for 2-D Jacobi."""

import argparse
from pathlib import Path

import numpy as np


LINE_BYTES = 128
ELEMENT_BYTES = 4
WARP_SIZE = 32
BLOCK_X = 32
BLOCK_Y = 8
REDUCTION_BLOCK = 256
ALLOC_ALIGN = 4096


def align_up(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def coalesced_lines(base, indices):
    indices = np.asarray(indices, dtype=np.int64)
    if indices.size == 0:
        return np.empty(0, dtype=np.uint64)
    addresses = ((base + indices * ELEMENT_BYTES) // LINE_BYTES) * LINE_BYTES
    _, first = np.unique(addresses, return_index=True)
    return addresses[np.sort(first)].astype(np.uint64)


def add_access(addresses, writes, base, indices, write):
    lines = coalesced_lines(base, indices)
    if lines.size:
        addresses.append(lines)
        writes.append(np.full(lines.size, write, dtype=np.uint8))


def finish(addresses, writes):
    if not addresses:
        return np.empty(0, np.uint64), np.empty(0, np.uint8)
    return np.concatenate(addresses), np.concatenate(writes)


def allocate_bases(size):
    cells = size * size
    grid_bytes = align_up(cells * ELEMENT_BYTES, ALLOC_ALIGN)
    grid_a = 0x10000000
    grid_b = grid_a + grid_bytes
    residual = grid_b + grid_bytes
    return grid_a, grid_b, residual


def make_iteration(size, source_base, destination_base, residual_base):
    k1_addr, k1_wr = [], []
    k2_addr, k2_wr = [], []

    # K1: one 32x8 block at a time. A warp is one row of 32 threads,
    # matching the CUDA block geometry in jacobi2d.cu.
    for block_y in range(0, size, BLOCK_Y):
        for block_x in range(0, size, BLOCK_X):
            for local_y in range(BLOCK_Y):
                y = block_y + local_y
                if y <= 0 or y >= size - 1:
                    continue
                x0 = max(1, block_x)
                x1 = min(size - 1, block_x + BLOCK_X)
                if x0 >= x1:
                    continue
                center = y * size + np.arange(x0, x1, dtype=np.int64)
                add_access(k1_addr, k1_wr, source_base, center - size, 0)
                add_access(k1_addr, k1_wr, source_base, center + size, 0)
                add_access(k1_addr, k1_wr, source_base, center - 1, 0)
                add_access(k1_addr, k1_wr, source_base, center + 1, 0)
                add_access(k1_addr, k1_wr, destination_base, center, 1)

    # K2: residual reduction. Every warp reads old and new grids. Each CUDA
    # block performs one atomic update to the single residual accumulator.
    cells = size * size
    for block_start in range(0, cells, REDUCTION_BLOCK):
        block_end = min(cells, block_start + REDUCTION_BLOCK)
        for warp_start in range(block_start, block_end, WARP_SIZE):
            indices = np.arange(
                warp_start, min(warp_start + WARP_SIZE, block_end), dtype=np.int64
            )
            add_access(k2_addr, k2_wr, source_base, indices, 0)
            add_access(k2_addr, k2_wr, destination_base, indices, 0)
        add_access(k2_addr, k2_wr, residual_base, [0], 1)

    return finish(k1_addr, k1_wr) + finish(k2_addr, k2_wr)


def build_trace(size, iterations):
    if size < 3:
        raise ValueError("size must be at least 3")
    if iterations < 1:
        raise ValueError("iterations must be positive")

    grid_a, grid_b, residual = allocate_bases(size)
    even = make_iteration(size, grid_a, grid_b, residual)
    odd = make_iteration(size, grid_b, grid_a, residual)

    arrays = [np.empty(iterations, dtype=object) for _ in range(4)]
    for iteration in range(iterations):
        selected = even if iteration % 2 == 0 else odd
        for output, values in zip(arrays, selected):
            output[iteration] = values
    return tuple(arrays)


def validate_trace(arrays, iterations):
    names = ("k1_addr", "k1_wr", "k2_addr", "k2_wr")
    if len(arrays) != 4:
        raise ValueError("trace must contain four arrays")
    for name, values in zip(names, arrays):
        if values.dtype != object or values.shape != (iterations,):
            raise ValueError(f"{name} must be an object array with one entry per iteration")
    for iteration in range(iterations):
        for address_index, write_index in ((0, 1), (2, 3)):
            address = arrays[address_index][iteration]
            write = arrays[write_index][iteration]
            if address.dtype != np.uint64 or write.dtype != np.uint8:
                raise ValueError("inner arrays have incorrect dtypes")
            if len(address) != len(write):
                raise ValueError("address/write lengths differ")
            if np.any(address % LINE_BYTES):
                raise ValueError("addresses must be 128-byte aligned")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=768, help="square grid dimension")
    parser.add_argument("--iterations", type=int, default=12)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("jacobi_768.npz"))
    args = parser.parse_args()

    arrays = build_trace(args.size, args.iterations)
    validate_trace(arrays, args.iterations)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.out,
        k1_addr=arrays[0],
        k1_wr=arrays[1],
        k2_addr=arrays[2],
        k2_wr=arrays[3],
    )
    print(f"grid={args.size}x{args.size} iterations={args.iterations}")
    print(f"K1 accesses/iteration={len(arrays[0][0])}")
    print(f"K2 accesses/iteration={len(arrays[2][0])}")
    print(f"wrote={args.out}")


if __name__ == "__main__":
    main()
