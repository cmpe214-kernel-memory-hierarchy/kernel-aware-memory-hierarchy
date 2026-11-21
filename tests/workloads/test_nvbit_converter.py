#!/usr/bin/env python3

import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "nvbit_converter", ROOT / "tools/nvbit/convert_nvbit_trace.py"
)
CONVERTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CONVERTER)


def launch(launch_id, name):
    return (
        "MEMTRACE: CTX 0x1 - LAUNCH - Kernel pc 0x2 - "
        f"Kernel name {name}(float*) - grid launch id {launch_id} - "
        "grid size 1,1,1 - block size 32,1,1 - nregs 8 - shmem 0 - "
        "cuda stream id 0\n"
    )


def access(launch_id, rw, mask, addresses, opcode="LDG"):
    values = list(addresses) + [0xDEADBEEF] * (32 - len(addresses))
    encoded = " ".join(f"0x{value:016x}" for value in values)
    return (
        f"MEMTRACE: CTX 0x1 - grid_launch_id {launch_id} - CTA 0,0,0 - "
        f"warp 0 - {opcode} - RW {rw} - mask 0x{mask:x} - {encoded}\n"
    )


class NvbitConverterTests(unittest.TestCase):
    def test_converts_masks_coalescing_and_iterations(self):
        lines = []
        for iteration in range(2):
            k1_id = iteration * 2
            k2_id = k1_id + 1
            lines.extend((launch(k1_id, "jacobi_step"), launch(k2_id, "residual_kernel")))
            lines.append(access(k1_id, "R", 0b111, [0x1004, 0x107C, 0x1080]))
            lines.append(access(k1_id, "W", 0b1, [0x2001], opcode="STG"))
            lines.append(access(k2_id, "R", 0b11, [0x3000, 0x3004]))

        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.log"
            trace.write_text("".join(lines))
            arrays, metadata = CONVERTER.parse_trace(
                trace, "jacobi_step", "residual_kernel"
            )

        CONVERTER.validate_arrays(arrays, expected_iterations=2)
        self.assertEqual(metadata["iterations"], 2)
        np.testing.assert_array_equal(
            arrays["k1_addr"][0], np.array([0x1000, 0x1080, 0x2000], np.uint64)
        )
        np.testing.assert_array_equal(
            arrays["k1_wr"][0], np.array([0, 0, 1], np.uint8)
        )
        np.testing.assert_array_equal(
            arrays["k2_addr"][0], np.array([0x3000], np.uint64)
        )

    def test_rejects_missing_kernel(self):
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.log"
            trace.write_text(launch(0, "jacobi_step") + access(0, "R", 1, [0x1000]))
            with self.assertRaisesRegex(ValueError, "both target kernels"):
                CONVERTER.parse_trace(trace, "jacobi_step", "residual_kernel")


if __name__ == "__main__":
    unittest.main()
