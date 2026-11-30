#!/usr/bin/env python3
"""Re-save a trace file in the compact offsets layout (lossless, no pickled objects).

Accepts any layout simulator/ctcsim.py can load (static, object arrays, or offsets)
and writes k1_addr/k1_wr/k1_off and k2_addr/k2_wr/k2_off with np.savez_compressed.
Extra fields phase/phase_names are kept. The output is checked against the input
before the script exits.

Usage (from the repository root):
  env -u LD_LIBRARY_PATH python3 tools/convert_trace.py IN.npz OUT.npz
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "simulator"))
from ctcsim import Trace  # noqa: E402


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    trace = Trace.load(src, do_dedupe=False)
    out = {}
    for j, k in enumerate(("k1", "k2")):
        parts = [it[j] for it in trace.k]
        out[k + "_addr"] = np.concatenate([a for a, _ in parts]).astype(np.uint64)
        out[k + "_wr"] = np.concatenate([w for _, w in parts]).astype(np.uint8)
        out[k + "_off"] = np.concatenate([[0], np.cumsum([len(a) for a, _ in parts])]).astype(np.int64)
    z = np.load(src, allow_pickle=True)
    for extra in ("phase", "phase_names"):
        if extra in z.files:
            out[extra] = z[extra]
    np.savez_compressed(dst, **out)
    back = Trace.load(dst, do_dedupe=False)
    same = back.iterations == trace.iterations and all(
        np.array_equal(x[j][0], y[j][0]) and np.array_equal(x[j][1], y[j][1])
        for x, y in zip(trace.k, back.k) for j in (0, 1))
    if not same:
        sys.exit("conversion check FAILED: %s differs from %s" % (dst, src))
    print("%s -> %s: %d iterations, %.1f MB -> %.1f MB, identical"
          % (src, dst, trace.iterations, os.path.getsize(src) / 1e6, os.path.getsize(dst) / 1e6))


if __name__ == "__main__":
    main()
