#!/usr/bin/env python3
"""Generate a graph-based PageRank memory trace."""

import argparse
import struct
from pathlib import Path

import numpy as np


LINE = 128
ELEM = 4
ALLOC_ALIGN = 4096


def load_csr(path):
    with open(path, "rb") as stream:
        header = stream.read(8)

        if len(header) != 8:
            raise ValueError("CSR file is too short")

        n, m = struct.unpack("<II", header)

        row_ptr = np.fromfile(stream, dtype="<i4", count=n + 1)
        col_indices = np.fromfile(stream, dtype="<i4", count=m)
        out_degree = np.fromfile(stream, dtype="<i4", count=n)

    if len(row_ptr) != n + 1:
        raise ValueError("CSR row-offset array is incomplete")

    if len(col_indices) != m:
        raise ValueError("CSR column array is incomplete")

    if len(out_degree) != n:
        raise ValueError("CSR degree array is incomplete")

    return (
        n,
        m,
        row_ptr.astype(np.int64),
        col_indices.astype(np.int64),
        out_degree.astype(np.int64),
    )


def align_up(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def coalesced_lines(base, indices):
    indices = np.asarray(indices, dtype=np.int64)

    if indices.size == 0:
        return np.empty(0, dtype=np.uint64)

    addresses = ((base + indices * ELEM) // LINE) * LINE

    # Keep each line once while preserving first-seen order.
    _, first = np.unique(addresses, return_index=True)

    return addresses[np.sort(first)].astype(np.uint64)


def add_access(address_parts, write_parts, base, indices, write):
    addresses = coalesced_lines(base, indices)

    if addresses.size:
        address_parts.append(addresses)
        write_parts.append(
            np.full(addresses.size, write, dtype=np.uint8)
        )


def finish(address_parts, write_parts):
    if not address_parts:
        return (
            np.empty(0, dtype=np.uint64),
            np.empty(0, dtype=np.uint8),
        )

    return (
        np.concatenate(address_parts),
        np.concatenate(write_parts),
    )


def make_trace(
    n,
    row_ptr,
    col_indices,
    out_degree,
    rank_base,
    next_rank_base,
    bases,
):
    k1_addresses = []
    k1_writes = []

    k2_addresses = []
    k2_writes = []

    # ------------------------------------------------------------
    # dangling_kernel phase
    # ------------------------------------------------------------
    for v0 in range(0, n, 32):
        vertices = np.arange(
            v0,
            min(v0 + 32, n),
            dtype=np.int64,
        )

        # Read out_degree[v].
        add_access(
            k1_addresses,
            k1_writes,
            bases["out_degree"],
            vertices,
            0,
        )

        dangling_vertices = vertices[
            out_degree[vertices] == 0
        ]

        # Read rank[v] only for dangling vertices.
        add_access(
            k1_addresses,
            k1_writes,
            rank_base,
            dangling_vertices,
            0,
        )

        # atomicAdd(dangling_sum, rank[v]).
        if dangling_vertices.size:
            add_access(
                k1_addresses,
                k1_writes,
                bases["dangling_sum"],
                [0],
                1,
            )

    # ------------------------------------------------------------
    # gather_kernel phase
    # ------------------------------------------------------------
    for v0 in range(0, n, 32):
        v1 = min(v0 + 32, n)

        vertices = np.arange(
            v0,
            v1,
            dtype=np.int64,
        )

        edge_start = int(row_ptr[v0])
        edge_end = int(row_ptr[v1])

        edge_positions = np.arange(
            edge_start,
            edge_end,
            dtype=np.int64,
        )

        sources = col_indices[edge_positions]

        # Read row_offsets[v].
        add_access(
            k1_addresses,
            k1_writes,
            bases["row_ptr"],
            vertices,
            0,
        )

        # Read row_offsets[v + 1].
        add_access(
            k1_addresses,
            k1_writes,
            bases["row_ptr"],
            vertices + 1,
            0,
        )

        # Read col_indices[e].
        add_access(
            k1_addresses,
            k1_writes,
            bases["col_indices"],
            edge_positions,
            0,
        )

        # Read out_degree[source].
        add_access(
            k1_addresses,
            k1_writes,
            bases["out_degree"],
            sources,
            0,
        )

        # Read rank[source] for non-dangling sources.
        live_sources = sources[
            out_degree[sources] > 0
        ]

        add_access(
            k1_addresses,
            k1_writes,
            rank_base,
            live_sources,
            0,
        )

        # Write gathered[v].
        add_access(
            k1_addresses,
            k1_writes,
            bases["gathered"],
            vertices,
            1,
        )

    # ------------------------------------------------------------
    # update_kernel phase
    # ------------------------------------------------------------
    for v0 in range(0, n, 32):
        vertices = np.arange(
            v0,
            min(v0 + 32, n),
            dtype=np.int64,
        )

        # Read gathered[v].
        add_access(
            k2_addresses,
            k2_writes,
            bases["gathered"],
            vertices,
            0,
        )

        # Read dangling_sum.
        add_access(
            k2_addresses,
            k2_writes,
            bases["dangling_sum"],
            [0],
            0,
        )

        # Write next_rank[v].
        add_access(
            k2_addresses,
            k2_writes,
            next_rank_base,
            vertices,
            1,
        )

    k1_addr, k1_wr = finish(
        k1_addresses,
        k1_writes,
    )

    k2_addr, k2_wr = finish(
        k2_addresses,
        k2_writes,
    )

    return k1_addr, k1_wr, k2_addr, k2_wr


def allocate_bases(n, m):
    # Synthetic but distinct device-memory base addresses.
    position = 0x10000000
    bases = {}

    arrays = [
        ("row_ptr", n + 1),
        ("col_indices", m),
        ("out_degree", n),
        ("rank_a", n),
        ("rank_b", n),
        ("gathered", n),
        ("dangling_sum", 1),
    ]

    for name, count in arrays:
        bases[name] = position
        position += align_up(
            count * ELEM,
            ALLOC_ALIGN,
        )

    return bases


def object_array(even, odd, iterations):
    result = np.empty(
        iterations,
        dtype=object,
    )

    for iteration in range(iterations):
        if iteration % 2 == 0:
            result[iteration] = even
        else:
            result[iteration] = odd

    return result


def main():
    here = Path(__file__).resolve().parent

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--csr",
        type=Path,
        default=here / "web-Google.csrbin",
    )

    parser.add_argument(
        "--iterations",
        type=int,
        default=50,
    )

    parser.add_argument(
        "--out",
        type=Path,
        default=here / "pagerank.npz",
    )

    args = parser.parse_args()

    if args.iterations <= 0:
        raise SystemExit(
            "--iterations must be positive"
        )

    n, m, row_ptr, col_indices, out_degree = load_csr(
        args.csr
    )

    bases = allocate_bases(n, m)

    # Even iterations:
    # rank_a is read and rank_b is written.
    even = make_trace(
        n,
        row_ptr,
        col_indices,
        out_degree,
        bases["rank_a"],
        bases["rank_b"],
        bases,
    )

    # Odd iterations:
    # rank_b is read and rank_a is written.
    odd = make_trace(
        n,
        row_ptr,
        col_indices,
        out_degree,
        bases["rank_b"],
        bases["rank_a"],
        bases,
    )

    args.out.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    np.savez_compressed(
        args.out,
        k1_addr=object_array(
            even[0],
            odd[0],
            args.iterations,
        ),
        k1_wr=object_array(
            even[1],
            odd[1],
            args.iterations,
        ),
        k2_addr=object_array(
            even[2],
            odd[2],
            args.iterations,
        ),
        k2_wr=object_array(
            even[3],
            odd[3],
            args.iterations,
        ),
    )

    print(f"graph vertices: {n}")
    print(f"graph edges: {m}")
    print(
        "dangling vertices: "
        f"{int(np.sum(out_degree == 0))}"
    )
    print(
        f"K1 accesses/iteration: {len(even[0])}"
    )
    print(
        f"K2 accesses/iteration: {len(even[2])}"
    )
    print(
        f"iterations stored: {args.iterations}"
    )
    print(f"wrote: {args.out}")


if __name__ == "__main__":
    main()