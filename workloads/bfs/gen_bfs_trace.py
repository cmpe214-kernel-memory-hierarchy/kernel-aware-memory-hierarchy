#!/usr/bin/env python3

import argparse
import struct
from pathlib import Path

import numpy as np


def read_csr(path):
    with open(path, "rb") as stream:
        n, m = struct.unpack("<II", stream.read(8))
        row_offsets = np.fromfile(stream, dtype=np.int32, count=n + 1)
        col_indices = np.fromfile(stream, dtype=np.int32, count=m)
        out_degree = np.fromfile(stream, dtype=np.int32, count=n)

    if len(row_offsets) != n + 1:
        raise ValueError("Invalid row-offset data")
    if len(col_indices) != m:
        raise ValueError("Invalid column-index data")
    if len(out_degree) != n:
        raise ValueError("Invalid degree data")

    return n, m, row_offsets, col_indices, out_degree


def build_outgoing_csr(n, row_offsets, col_indices):
    # The input CSR stores incoming edges:
    # destination v receives sources in col_indices[row_offsets[v]:row_offsets[v+1]].
    # Reconstruct outgoing adjacency for normal BFS traversal.
    destinations = np.repeat(
        np.arange(n, dtype=np.int32),
        np.diff(row_offsets),
    )

    order = np.argsort(col_indices, kind="stable")
    sources_sorted = col_indices[order]
    destinations_sorted = destinations[order]

    counts = np.bincount(sources_sorted, minlength=n)
    out_offsets = np.empty(n + 1, dtype=np.int64)
    out_offsets[0] = 0
    np.cumsum(counts, out=out_offsets[1:])

    return out_offsets, destinations_sorted


def object_array(levels):
    result = np.empty(len(levels), dtype=object)

    for index, values in enumerate(levels):
        result[index] = values

    return result


def align_up(value, alignment=0x100000):
    return (value + alignment - 1) & ~(alignment - 1)


def generate_trace(n, out_offsets, out_neighbors, source):
    row_base = 0x100000000
    adjacency_base = row_base + align_up((n + 1) * 4)
    visited_base = adjacency_base + align_up(len(out_neighbors) * 4)
    frontier_base = visited_base + align_up(n)
    next_frontier_base = frontier_base + align_up(n * 4)

    visited = np.zeros(n, dtype=np.bool_)
    visited[source] = True

    frontier = np.asarray([source], dtype=np.int32)

    k1_addr_levels = []
    k1_wr_levels = []
    k2_addr_levels = []
    k2_wr_levels = []

    edges_examined = 0
    vertices_reached = 1

    while frontier.size:
        k1_addresses = []
        k2_addresses = []
        candidate_vertices = []

        for position, vertex_value in enumerate(frontier):
            vertex = int(vertex_value)

            # Read the current frontier entry.
            k1_addresses.append(frontier_base + position * 4)

            # Read the outgoing adjacency boundaries.
            begin = int(out_offsets[vertex])
            end = int(out_offsets[vertex + 1])

            k1_addresses.append(row_base + vertex * 4)
            k1_addresses.append(row_base + (vertex + 1) * 4)

            # Read every outgoing neighbor and its visited state.
            for edge_index in range(begin, end):
                neighbor = int(out_neighbors[edge_index])

                k1_addresses.append(adjacency_base + edge_index * 4)
                k1_addresses.append(visited_base + neighbor)

                if not visited[neighbor]:
                    candidate_vertices.append(neighbor)

            edges_examined += end - begin

        if candidate_vertices:
            next_frontier = np.unique(
                np.asarray(candidate_vertices, dtype=np.int32)
            )
            visited[next_frontier] = True
        else:
            next_frontier = np.empty(0, dtype=np.int32)

        # K2 writes newly visited vertices and the next frontier.
        for position, vertex_value in enumerate(next_frontier):
            vertex = int(vertex_value)

            k2_addresses.append(visited_base + vertex)
            k2_addresses.append(next_frontier_base + position * 4)

        k1_addr_levels.append(
            np.asarray(k1_addresses, dtype=np.uint64)
        )
        k1_wr_levels.append(
            np.zeros(len(k1_addresses), dtype=np.uint8)
        )
        k2_addr_levels.append(
            np.asarray(k2_addresses, dtype=np.uint64)
        )
        k2_wr_levels.append(
            np.ones(len(k2_addresses), dtype=np.uint8)
        )

        vertices_reached += len(next_frontier)
        frontier = next_frontier

    return (
        k1_addr_levels,
        k1_wr_levels,
        k2_addr_levels,
        k2_wr_levels,
        edges_examined,
        vertices_reached,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Generate a dynamic BFS memory trace from CSR graph data."
    )
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=int, default=0)

    args = parser.parse_args()

    n, m, row_offsets, col_indices, out_degree = read_csr(args.graph)

    if args.source < 0 or args.source >= n:
        raise ValueError(
            f"Source must be between 0 and {n - 1}"
        )

    out_offsets, out_neighbors = build_outgoing_csr(
        n,
        row_offsets,
        col_indices,
    )

    (
        k1_addr_levels,
        k1_wr_levels,
        k2_addr_levels,
        k2_wr_levels,
        edges_examined,
        vertices_reached,
    ) = generate_trace(
        n,
        out_offsets,
        out_neighbors,
        args.source,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)

    np.savez_compressed(
        args.out,
        k1_addr=object_array(k1_addr_levels),
        k1_wr=object_array(k1_wr_levels),
        k2_addr=object_array(k2_addr_levels),
        k2_wr=object_array(k2_wr_levels),
    )

    print(f"graph vertices: {n}")
    print(f"graph edges: {m}")
    print(f"BFS source: {args.source}")
    print(f"vertices reached: {vertices_reached}")
    print(f"edges examined: {edges_examined}")
    print(f"levels stored: {len(k1_addr_levels)}")
    print(f"K1 accesses, first level: {len(k1_addr_levels[0])}")
    print(f"K2 accesses, first level: {len(k2_addr_levels[0])}")
    print(f"wrote: {args.out}")


if __name__ == "__main__":
    main()
