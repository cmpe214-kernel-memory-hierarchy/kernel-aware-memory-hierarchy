#!/usr/bin/env python3
"""Regression tests for the Jacobi and SpMV trace generators."""

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np


ROOT = Path(__file__).resolve().parents[2]


def load_module(name, relative_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


JACOBI = load_module("jacobi_trace", "workloads/jacobi/gen_jacobi_trace.py")
SPMV = load_module("spmv_trace", "workloads/spmv/gen_spmv_trace.py")


class JacobiTraceTests(unittest.TestCase):
    def test_dynamic_ping_pong_trace(self):
        arrays = JACOBI.build_trace(35, 3)
        JACOBI.validate_trace(arrays, 3)
        self.assertTrue(np.array_equal(arrays[0][0], arrays[0][2]))
        self.assertFalse(np.array_equal(arrays[0][0], arrays[0][1]))
        self.assertTrue(np.any(arrays[1][0] == 1))
        self.assertTrue(np.any(arrays[3][0] == 1))

    def test_invalid_grid(self):
        with self.assertRaises(ValueError):
            JACOBI.build_trace(2, 1)


class SpmvTraceTests(unittest.TestCase):
    def test_static_trace_is_deterministic(self):
        first = SPMV.build_trace(65, 5, 214)
        second = SPMV.build_trace(65, 5, 214)
        SPMV.validate_trace(first)
        for a, b in zip(first, second):
            self.assertTrue(np.array_equal(a, b))
        self.assertTrue(np.any(first[1] == 1))
        self.assertTrue(np.any(first[3] == 1))

    def test_csr_rows_are_sorted_unique_and_contain_diagonal(self):
        rows, width = 17, 7
        row_ptr, columns = SPMV.make_csr(rows, width, 99)
        self.assertEqual(int(row_ptr[-1]), rows * width)
        for row in range(rows):
            values = columns[row_ptr[row]:row_ptr[row + 1]]
            self.assertEqual(len(np.unique(values)), width)
            self.assertIn(row, values)

    def test_invalid_width(self):
        with self.assertRaises(ValueError):
            SPMV.build_trace(8, 9, 1)


class SimulatorCompatibilityTests(unittest.TestCase):
    def run_simulator(self, arrays, iterations):
        with tempfile.TemporaryDirectory(prefix="workload-trace-test-") as directory:
            directory = Path(directory)
            trace = directory / "trace.npz"
            output = directory / "results"
            np.savez_compressed(
                trace,
                k1_addr=arrays[0], k1_wr=arrays[1],
                k2_addr=arrays[2], k2_wr=arrays[3],
            )
            command = [
                sys.executable, str(ROOT / "simulator/ctcsim.py"),
                "--trace", str(trace), "--iters", str(iterations),
                "--jobs", "1", "--reverse-check", "--out", str(output),
            ]
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((output / "summary.csv").exists())
            self.assertTrue((output / "summary.json").exists())
            self.assertIn("Reverse-order phase picks", result.stdout)

    def test_jacobi_trace_runs_in_simulator(self):
        self.run_simulator(JACOBI.build_trace(35, 4), 4)

    def test_spmv_trace_runs_in_simulator(self):
        self.run_simulator(SPMV.build_trace(65, 5, 214), 4)


if __name__ == "__main__":
    unittest.main()
