#!/usr/bin/env python3

import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent


def run_case(label, trace_name, iterations, reverse=False):
    with tempfile.TemporaryDirectory(prefix="ctcsim-report-") as temp_dir:
        output_dir = Path(temp_dir)

        command = [
            sys.executable,
            str(HERE / "ctcsim.py"),
            "--trace",
            str(HERE.parent / "tests" / "simulator" / "basic" / trace_name),
            "--iters",
            str(iterations),
            "--jobs",
            "1",
            "--out",
            str(output_dir),
        ]

        if reverse:
            command.append("--reverse-check")

        environment = os.environ.copy()
        environment.pop("LD_LIBRARY_PATH", None)

        result = subprocess.run(
            command,
            cwd=HERE,
            env=environment,
            text=True,
            capture_output=True,
        )

        if result.returncode != 0:
            print(result.stdout)
            print(result.stderr, file=sys.stderr)
            raise AssertionError(
                "%s failed with exit code %d"
                % (label, result.returncode)
            )

        required_files = [
            output_dir / "summary.csv",
            output_dir / "summary.json",
        ]

        for path in required_files:
            assert path.exists(), "%s was not created" % path

        with open(output_dir / "summary.csv", newline="") as file:
            rows = list(csv.DictReader(file))

        with open(output_dir / "summary.json") as file:
            summary = json.load(file)

        print("[PASS]", label)
        return result.stdout, rows, summary


def main():
    # Case 1: genuinely zero baseline after warm-up.
    output, rows, summary = run_case(
        "tiny zero-baseline trace",
        "01_single_read.npz",
        1,
        reverse=True,
    )

    assert "STEADY STATE: no post-trial iterations" in output

    assert all(
        row["all_vs_best_fixed_pct"] == "N/A"
        for row in rows
    )

    assert all(
        row["steady_vs_best_fixed_pct"] == "N/A"
        for row in rows
    )

    # Confirm JSON also contains the N/A values.
    assert all(
        row["all_vs_best_fixed_pct"] == "N/A"
        for row in summary["rows"]
    )

    # Case 2: normal traffic, but an empty steady-state window.
    output, rows, summary = run_case(
        "short normal trace",
        "02_capacity_miss.npz",
        1,
        reverse=True,
    )

    assert "STEADY STATE: no post-trial iterations" in output

    assert any(
        row["all_vs_best_fixed_pct"] != "N/A"
        for row in rows
    )

    assert all(
        row["steady_vs_best_fixed_pct"] == "N/A"
        for row in rows
    )

    # Case 3: normal 50-iteration run.
    output, rows, summary = run_case(
        "normal 50-iteration trace",
        "02_capacity_miss.npz",
        50,
        reverse=True,
    )

    assert "STEADY STATE: iterations 5-50" in output

    assert all(
        row["all_vs_best_fixed_pct"] != "N/A"
        for row in rows
    )

    assert all(
        row["steady_vs_best_fixed_pct"] != "N/A"
        for row in rows
    )

    print()
    print("RESULT: REPORTING TESTS PASSED")


if __name__ == "__main__":
    main()