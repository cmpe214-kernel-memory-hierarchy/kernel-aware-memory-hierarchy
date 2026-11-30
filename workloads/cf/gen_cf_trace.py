#!/usr/bin/env python3
"""Generate a model-based trace for collaborative filtering (ALS-style matrix factorisation).

Ratings form a bipartite user-item graph. Each iteration has two kernels:

  K1 update_users: one warp per user (lanes = factor dimensions). For each of the user's
     ratings: read item_idx[e] and value[e] (CSR by user), then gather the rated item's
     factor row (F floats); finally write the user's factor row.
  K2 update_items: one warp per item, the same over the item's ratings (CSC by item),
     gathering the factor rows of the users who rated it; then write the item's factor row.

Defaults: 262,144 users and 8,192 items with F = 32 floats (one 128-byte line per factor
row), so user factors are 32 MiB (bigger than the 4 MiB L2) and item factors 1 MiB (fits
in L2). About 2 M ratings, with Zipf-distributed item popularity (alpha 1.0) and user
activity (alpha 0.6) over randomly permuted ids.

Prediction, written before the first run: K1 (gathers over the small item factors) picks
fewer CTC ways than K2 (gathers over the large user factors); the per-kernel oracle beats
best fixed; the flush-only control does not reproduce the gain.

Model assumptions: each warp instruction touches one 128-byte line (broadcast index/value
reads, coalesced factor rows); resident warps run in waves of --wave warps, in lockstep
within a wave (for each rating position, every warp in the wave with that many ratings
issues its accesses, in warp order); no L1, shared memory or SM scheduling; the
least-squares arithmetic is not modelled, only its memory accesses. Factors are read by
id, not by value, so every iteration issues the same addresses: the trace is static
(one iteration, repeated with --iters).
"""

import argparse
from pathlib import Path

import numpy as np

LINE = 128
FLOAT = 4
ALIGN = 1 << 16


def align_up(v, a=ALIGN):
    return (v + a - 1) // a * a


def zipf_ids(rng, n, size, alpha):
    p = np.arange(1, n + 1, dtype=np.float64) ** (-alpha)
    cdf = np.cumsum(p / p.sum())
    r = np.minimum(np.searchsorted(cdf, rng.random(size), side="right"), n - 1)
    return rng.permutation(n)[r]


def kernel(rows, cols, n_rows, ptr_base, idx_base, val_base, own_base, other_base, f_bytes, wave):
    """Accesses of one gather kernel. rows/cols: ratings sorted by row (row = warp)."""
    order = np.lexsort((cols, rows))
    rows, cols = rows[order], cols[order]
    e = np.arange(len(rows), dtype=np.int64)                      # position in this kernel's CSR
    start = np.searchsorted(rows, np.arange(n_rows))
    k = e - start[rows]                                           # rating position within the row
    w = rows // wave                                              # wave of the row's warp
    line = lambda b, off: (b + off) // LINE * LINE
    # rating accesses: idx, val, gathered factor row
    r_lines = np.stack([line(idx_base, e * 4), line(val_base, e * 4), other_base + cols * f_bytes], axis=1)
    r_key = np.stack([w, np.ones_like(w), k, rows], axis=1)
    # prologue (read row_ptr[row]) and epilogue (write own factor row) per warp
    r_all = np.arange(n_rows, dtype=np.int64)
    p_lines, p_key = line(ptr_base, r_all * 4), np.stack([r_all // wave, np.zeros_like(r_all), np.zeros_like(r_all), r_all], 1)
    x_lines, x_key = own_base + r_all * f_bytes, np.stack([r_all // wave, np.full_like(r_all, 2), np.zeros_like(r_all), r_all], 1)
    keys = np.concatenate([np.repeat(r_key, 3, axis=0), p_key, x_key])
    slot = np.concatenate([np.tile(np.arange(3), len(e)), np.zeros(n_rows, np.int64), np.zeros(n_rows, np.int64)])
    lines = np.concatenate([r_lines.ravel(), p_lines, x_lines])
    wr = np.concatenate([np.zeros(3 * len(e) + n_rows, np.uint8), np.ones(n_rows, np.uint8)])
    o = np.lexsort((slot, keys[:, 3], keys[:, 2], keys[:, 1], keys[:, 0]))
    return lines[o].astype(np.uint64), wr[o]


def build(a):
    rng = np.random.default_rng(a.seed)
    u = zipf_ids(rng, a.users, a.ratings, a.user_alpha)
    i = zipf_ids(rng, a.items, a.ratings, a.item_alpha)
    key = np.unique(u.astype(np.int64) * a.items + i)
    u, i = key // a.items, key % a.items
    f_bytes = a.factors * FLOAT
    base = 0x10000000
    layout = {}
    for name, nbytes in (("uptr", (a.users + 1) * 4), ("uidx", len(u) * 4), ("uval", len(u) * 4),
                         ("iptr", (a.items + 1) * 4), ("iidx", len(u) * 4), ("ival", len(u) * 4),
                         ("ufac", a.users * f_bytes), ("ifac", a.items * f_bytes)):
        layout[name] = base
        base += align_up(nbytes)
    k1 = kernel(u, i, a.users, layout["uptr"], layout["uidx"], layout["uval"], layout["ufac"], layout["ifac"],
                f_bytes, a.wave)
    k2 = kernel(i, u, a.items, layout["iptr"], layout["iidx"], layout["ival"], layout["ifac"], layout["ufac"],
                f_bytes, a.wave)
    info = dict(ratings=len(u), ufac=a.users * f_bytes / 2 ** 20, ifac=a.items * f_bytes / 2 ** 20,
                active_users=len(np.unique(u)), max_item_deg=int(np.bincount(i).max()))
    return k1, k2, info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--users", type=int, default=1 << 18)
    ap.add_argument("--items", type=int, default=1 << 13)
    ap.add_argument("--ratings", type=int, default=1 << 21, help="ratings drawn before removing duplicates")
    ap.add_argument("--factors", type=int, default=32, help="floats per factor row")
    ap.add_argument("--user-alpha", type=float, default=0.6)
    ap.add_argument("--item-alpha", type=float, default=1.0)
    ap.add_argument("--wave", type=int, default=2048, help="resident warps that run in lockstep")
    ap.add_argument("--seed", type=int, default=214)
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("cf.npz"))
    a = ap.parse_args()
    (k1a, k1w), (k2a, k2w), info = build(a)
    for x in (k1a, k2a):
        assert not np.any(x % LINE)
    np.savez_compressed(a.out, k1_addr=k1a, k1_wr=k1w, k2_addr=k2a, k2_wr=k2w)
    print("users %d (%.1f MiB factors, %d with ratings), items %d (%.2f MiB factors), %d ratings, "
          "most-rated item %d" % (a.users, info["ufac"], info["active_users"], a.items, info["ifac"],
                                  info["ratings"], info["max_item_deg"]))
    print("static trace: K1 %d accesses, K2 %d accesses per iteration" % (len(k1a), len(k2a)))
    print("wrote %s (%.1f MB)" % (a.out, a.out.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
