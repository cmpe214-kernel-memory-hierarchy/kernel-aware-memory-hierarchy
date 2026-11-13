#!/usr/bin/env python3
"""Generate a deterministic CSR SpMV plus vector-update memory trace."""

import argparse
from pathlib import Path

import numpy as np


LINE_BYTES = 128
ELEMENT_BYTES = 4
WARP_SIZE = 32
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


def make_csr(rows, nnz_per_row, seed):
    if rows < 1 or nnz_per_row < 1 or nnz_per_row > rows:
        raise ValueError("require rows >= nnz-per-row >= 1")
    row_ptr = np.arange(rows + 1, dtype=np.int64) * nnz_per_row
    columns = np.empty(rows * nnz_per_row, dtype=np.int64)
    for row in range(rows):
        # This 32-bit LCG is also used by spmv_csr.cu so both paths construct
        # the exact same matrix without storing a separate matrix file.
        state = (seed ^ (((row + 1) * 0x9E3779B9) & 0xFFFFFFFF)) & 0xFFFFFFFF
        selected = {row}
        while len(selected) < nnz_per_row:
            state = (1664525 * state + 1013904223) & 0xFFFFFFFF
            selected.add(state % rows)
        columns[row * nnz_per_row:(row + 1) * nnz_per_row] = sorted(selected)
    return row_ptr, columns


def allocate_bases(rows, nnz):
    position = 0x20000000
    bases = {}
    for name, count in (
        ("row_ptr", rows + 1),
        ("columns", nnz),
        ("values", nnz),
        ("x", rows),
        ("y", rows),
    ):
        bases[name] = position
        position += align_up(count * ELEMENT_BYTES, ALLOC_ALIGN)
    return bases


def build_trace(rows, nnz_per_row, seed):
    row_ptr, columns = make_csr(rows, nnz_per_row, seed)
    bases = allocate_bases(rows, len(columns))
    k1_addr, k1_wr = [], []
    k2_addr, k2_wr = [], []

    # K1: one thread computes one CSR row. Group 32 neighboring rows as a warp.
    for row0 in range(0, rows, WARP_SIZE):
        warp_rows = np.arange(row0, min(row0 + WARP_SIZE, rows), dtype=np.int64)
        add_access(k1_addr, k1_wr, bases["row_ptr"], warp_rows, 0)
        add_access(k1_addr, k1_wr, bases["row_ptr"], warp_rows + 1, 0)
        # All rows have the same width, so active lanes execute one loop offset
        # together. Coalesce each load instruction separately; combining the
        # entire row would incorrectly merge requests from different loop steps.
        for offset in range(nnz_per_row):
            edge_positions = row_ptr[warp_rows] + offset
            warp_columns = columns[edge_positions]
            add_access(k1_addr, k1_wr, bases["columns"], edge_positions, 0)
            add_access(k1_addr, k1_wr, bases["values"], edge_positions, 0)
            add_access(k1_addr, k1_wr, bases["x"], warp_columns, 0)
        add_access(k1_addr, k1_wr, bases["y"], warp_rows, 1)

    # K2: x = 0.1*x + 0.9*y, a streaming vector update.
    for row0 in range(0, rows, WARP_SIZE):
        warp_rows = np.arange(row0, min(row0 + WARP_SIZE, rows), dtype=np.int64)
        add_access(k2_addr, k2_wr, bases["x"], warp_rows, 0)
        add_access(k2_addr, k2_wr, bases["y"], warp_rows, 0)
        add_access(k2_addr, k2_wr, bases["x"], warp_rows, 1)

    return finish(k1_addr, k1_wr) + finish(k2_addr, k2_wr)


def validate_trace(arrays):
    if len(arrays) != 4:
        raise ValueError("trace must contain four arrays")
    for address_index, write_index in ((0, 1), (2, 3)):
        address = arrays[address_index]
        write = arrays[write_index]
        if address.dtype != np.uint64 or write.dtype != np.uint8:
            raise ValueError("arrays have incorrect dtypes")
        if len(address) != len(write):
            raise ValueError("address/write lengths differ")
        if np.any(address % LINE_BYTES):
            raise ValueError("addresses must be 128-byte aligned")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=32768)
    parser.add_argument("--nnz-per-row", type=int, default=16)
    parser.add_argument("--seed", type=int, default=214)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("spmv_32768.npz"))
    args = parser.parse_args()

    arrays = build_trace(args.rows, args.nnz_per_row, args.seed)
    validate_trace(arrays)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.out,
        k1_addr=arrays[0], k1_wr=arrays[1],
        k2_addr=arrays[2], k2_wr=arrays[3],
    )
    print(f"rows={args.rows} nnz={args.rows * args.nnz_per_row} seed={args.seed}")
    print(f"K1 accesses/iteration={len(arrays[0])}")
    print(f"K2 accesses/iteration={len(arrays[2])}")
    print(f"wrote={args.out}")


if __name__ == "__main__":
    main()
