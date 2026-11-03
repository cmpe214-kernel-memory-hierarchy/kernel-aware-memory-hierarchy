#!/usr/bin/env python3
"""Create a small changing-traffic trace for testing the adaptive simulator."""
import numpy as np

def phase(phase_id, n=20000):
    base = phase_id * 16 * n
    # Phase 0 is mostly streaming; phase 1 is a reused/irregular pattern.
    if phase_id % 2 == 0:
        k1 = base + np.arange(n, dtype=np.uint64) * 128
        k2 = base + np.arange(n, dtype=np.uint64)[::-1] * 128 + 8 * 1024 * 1024
    else:
        x = (np.arange(n, dtype=np.uint64) * 37) % 8192
        k1 = base + x * 128
        k2 = base + ((x * 13) % 16384) * 128 + 8 * 1024 * 1024
    return k1, np.zeros(n, np.uint8), k2, np.ones(n, np.uint8)

items = [phase(i) for i in range(20)]
np.savez(
    "dynamic_example.npz",
    k1_addr=np.array([x[0] for x in items], dtype=object),
    k1_wr=np.array([x[1] for x in items], dtype=object),
    k2_addr=np.array([x[2] for x in items], dtype=object),
    k2_wr=np.array([x[3] for x in items], dtype=object),
)
print("wrote dynamic_example.npz with 20 changing iterations")
