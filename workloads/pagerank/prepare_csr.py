"""Convert a SNAP edge-list file to the binary CSR format used by the CUDA program.

Output format:
  uint32 n, uint32 m
  int32  row_offsets[n + 1]
  int32  col_indices[m]
  int32  out_degree[n]
"""

import struct
import re
import sys
from pathlib import Path

import numpy as np


def read_edges(path):
    sources = []
    destinations = []
    declared_nodes = None
    declared_edges = None
    with open(path, "r", encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("# Nodes:"):
                match = re.search(r"Nodes:\s*(\d+)\s+Edges:\s*(\d+)", line)
                if match:
                    declared_nodes = int(match.group(1))
                    declared_edges = int(match.group(2))
                continue
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            src, dst = int(parts[0]), int(parts[1])
            sources.append(src)
            destinations.append(dst)
    sources = np.asarray(sources, dtype=np.int32)
    destinations = np.asarray(destinations, dtype=np.int32)
    if declared_edges is not None and declared_edges != len(sources):
        raise ValueError(
            f"Header says {declared_edges} edges, but parsed {len(sources)}"
        )
    return sources, destinations, declared_nodes


def build_incoming_csr(sources, destinations, n):
    m = len(sources)
    counts = np.bincount(destinations, minlength=n).astype(np.int32)
    row_offsets = np.empty(n + 1, dtype=np.int32)
    row_offsets[0] = 0
    np.cumsum(counts, out=row_offsets[1:])

    col_indices = np.empty(m, dtype=np.int32)
    next_slot = row_offsets[:-1].copy()
    for src, dst in zip(sources, destinations):
        pos = next_slot[dst]
        col_indices[pos] = src
        next_slot[dst] += 1

    out_degree = np.bincount(sources, minlength=n).astype(np.int32)
    return row_offsets, col_indices, out_degree


def write_binary(output_path, row_offsets, col_indices, out_degree):
    n = len(out_degree)
    m = len(col_indices)
    with open(output_path, "wb") as stream:
        stream.write(struct.pack("<II", n, m))
        row_offsets.tofile(stream)
        col_indices.tofile(stream)
        out_degree.tofile(stream)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python prepare_csr.py INPUT_EDGELIST OUTPUT_BIN")
    input_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])
    sources, destinations, declared_nodes = read_edges(input_path)
    actual_ids = np.unique(np.concatenate((sources, destinations)))
    if declared_nodes is not None and len(actual_ids) != declared_nodes:
        raise ValueError(
            f"Header says {declared_nodes} vertices, but found "
            f"{len(actual_ids)} unique vertex IDs"
        )

    # SNAP IDs may have gaps. Remap the actual IDs to dense IDs 0..n-1.
    sources = np.searchsorted(actual_ids, sources).astype(np.int32)
    destinations = np.searchsorted(actual_ids, destinations).astype(np.int32)
    n = len(actual_ids)
    row_offsets, col_indices, out_degree = build_incoming_csr(
        sources, destinations, n
    )
    write_binary(output_path, row_offsets, col_indices, out_degree)
    print(f"vertices={n} edges={len(sources)}")
    print(f"dangling_vertices={(out_degree == 0).sum()}")
    print(f"wrote={output_path}")


if __name__ == "__main__":
    main()
