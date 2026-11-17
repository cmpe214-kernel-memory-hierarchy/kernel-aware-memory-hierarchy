#!/usr/bin/env python3
"""Convert patched NVBit 1.8.1 mem_trace output to ctcsim NPZ input."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np


LINE_BYTES = 128

LAUNCH_RE = re.compile(
    r"^MEMTRACE: .* - LAUNCH - Kernel pc .* - Kernel name (.*?) "
    r"- grid launch id (\d+) -"
)
ACCESS_RE = re.compile(
    r"^MEMTRACE: .* - grid_launch_id (\d+) - CTA .* - warp \d+ - "
    r"(\S+) - RW ([RW]) - mask 0x([0-9a-fA-F]+) - (.*)$"
)

WORKLOAD_KERNELS = {
    "jacobi": ("jacobi_step", "residual_kernel"),
    "spmv": ("spmv_kernel", "vector_update"),
}


def classify_kernel(name, k1_pattern, k2_pattern):
    k1 = k1_pattern in name
    k2 = k2_pattern in name
    if k1 and k2:
        raise ValueError(f"kernel matches both K1 and K2 patterns: {name}")
    if k1:
        return "k1"
    if k2:
        return "k2"
    return None


def parse_trace(path, k1_pattern, k2_pattern):
    launches = {}
    accesses = defaultdict(lambda: ([], []))
    record_counts = defaultdict(int)

    with open(path, "r", encoding="utf-8", errors="replace") as stream:
        for line_number, line in enumerate(stream, 1):
            line = line.rstrip("\n")
            launch_match = LAUNCH_RE.match(line)
            if launch_match:
                name, launch_text = launch_match.groups()
                launch_id = int(launch_text)
                launches[launch_id] = {
                    "name": name,
                    "kind": classify_kernel(name, k1_pattern, k2_pattern),
                }
                continue

            access_match = ACCESS_RE.match(line)
            if not access_match:
                continue

            launch_text, opcode, rw, mask_text, address_text = access_match.groups()
            launch_id = int(launch_text)
            if launch_id not in launches:
                raise ValueError(
                    f"line {line_number}: access precedes launch metadata for ID {launch_id}"
                )
            if launches[launch_id]["kind"] is None:
                continue

            mask = int(mask_text, 16)
            address_tokens = address_text.split()
            if len(address_tokens) != 32:
                raise ValueError(
                    f"line {line_number}: expected 32 lane addresses, got {len(address_tokens)}"
                )

            instruction_lines = []
            seen = set()
            for lane, token in enumerate(address_tokens):
                if not (mask & (1 << lane)):
                    continue
                address = int(token, 16)
                if address == 0:
                    raise ValueError(
                        f"line {line_number}: active lane {lane} has a zero address"
                    )
                cache_line = address & ~(LINE_BYTES - 1)
                if cache_line not in seen:
                    seen.add(cache_line)
                    instruction_lines.append(cache_line)

            address_output, write_output = accesses[launch_id]
            address_output.extend(instruction_lines)
            write_output.extend([1 if rw == "W" else 0] * len(instruction_lines))
            record_counts[launch_id] += 1

    selected = {"k1": [], "k2": []}
    for launch_id in sorted(launches):
        kind = launches[launch_id]["kind"]
        if kind is not None:
            selected[kind].append(launch_id)

    if not selected["k1"] or not selected["k2"]:
        names = [entry["name"] for entry in launches.values()]
        raise ValueError(
            "did not find both target kernels; launches were: " + ", ".join(names)
        )
    if len(selected["k1"]) != len(selected["k2"]):
        raise ValueError(
            f"K1/K2 launch count mismatch: {len(selected['k1'])} vs {len(selected['k2'])}"
        )

    arrays = {}
    for kind in ("k1", "k2"):
        address_iterations = np.empty(len(selected[kind]), dtype=object)
        write_iterations = np.empty(len(selected[kind]), dtype=object)
        for index, launch_id in enumerate(selected[kind]):
            address_values, write_values = accesses[launch_id]
            address_iterations[index] = np.asarray(address_values, dtype=np.uint64)
            write_iterations[index] = np.asarray(write_values, dtype=np.uint8)
        arrays[f"{kind}_addr"] = address_iterations
        arrays[f"{kind}_wr"] = write_iterations

    metadata = {
        "source": str(path),
        "line_bytes": LINE_BYTES,
        "k1_pattern": k1_pattern,
        "k2_pattern": k2_pattern,
        "iterations": len(selected["k1"]),
        "launches": [
            {
                "grid_launch_id": launch_id,
                "kernel": launches[launch_id]["name"],
                "kind": launches[launch_id]["kind"],
                "warp_memory_records": record_counts[launch_id],
                "cache_line_accesses": len(accesses[launch_id][0]),
            }
            for launch_id in sorted(launches)
            if launches[launch_id]["kind"] is not None
        ],
    }
    return arrays, metadata


def validate_arrays(arrays, expected_iterations=None):
    for key in ("k1_addr", "k1_wr", "k2_addr", "k2_wr"):
        if key not in arrays or arrays[key].dtype != object:
            raise ValueError(f"{key} must be a one-dimensional object array")
    iterations = len(arrays["k1_addr"])
    if expected_iterations is not None and iterations != expected_iterations:
        raise ValueError(
            f"expected {expected_iterations} iterations, found {iterations}"
        )
    if any(len(arrays[key]) != iterations for key in arrays):
        raise ValueError("trace arrays have different iteration counts")
    for iteration in range(iterations):
        for kind in ("k1", "k2"):
            address = arrays[f"{kind}_addr"][iteration]
            write = arrays[f"{kind}_wr"][iteration]
            if len(address) != len(write):
                raise ValueError(f"{kind} iteration {iteration}: address/write mismatch")
            if np.any(address % LINE_BYTES):
                raise ValueError(f"{kind} iteration {iteration}: unaligned address")
            if np.any((write != 0) & (write != 1)):
                raise ValueError(f"{kind} iteration {iteration}: invalid write flag")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workload", choices=sorted(WORKLOAD_KERNELS))
    parser.add_argument("--k1-pattern")
    parser.add_argument("--k2-pattern")
    parser.add_argument("--expect-iterations", type=int)
    args = parser.parse_args()

    if args.workload:
        default_k1, default_k2 = WORKLOAD_KERNELS[args.workload]
    else:
        default_k1 = default_k2 = None
    k1_pattern = args.k1_pattern or default_k1
    k2_pattern = args.k2_pattern or default_k2
    if not k1_pattern or not k2_pattern:
        parser.error("provide --workload or both --k1-pattern and --k2-pattern")

    arrays, metadata = parse_trace(args.input, k1_pattern, k2_pattern)
    validate_arrays(arrays, args.expect_iterations)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    metadata_path = args.out.with_suffix(".metadata.json")
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n")

    print(f"iterations={metadata['iterations']}")
    for kind in ("k1", "k2"):
        counts = [len(values) for values in arrays[f"{kind}_addr"]]
        print(f"{kind}: cache-line accesses min={min(counts)} max={max(counts)}")
    print(f"wrote={args.out}")
    print(f"metadata={metadata_path}")


if __name__ == "__main__":
    main()
