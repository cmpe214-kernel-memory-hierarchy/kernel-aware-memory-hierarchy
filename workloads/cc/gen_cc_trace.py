#!/usr/bin/env python3
"""Generate a model-based trace for connected components by label propagation on an R-MAT graph.

Graph: Graph500-style R-MAT (a, b, c = 0.57, 0.19, 0.19), 2^scale vertices and
edge_factor * 2^scale undirected edges, symmetrised, self-loops and duplicates removed,
vertex ids randomly permuted (as Graph500 does), stored as CSR (int32 row_ptr and col).

Kernels (one thread per vertex, 32 consecutive vertices per warp):
  K1 cc_propagate: read row_ptr[v], row_ptr[v+1] and label[v]; for k = 0..deg(v)-1 read
     col[row_ptr[v]+k] and label[col[...]] (gather); write label_new[v] = min over them.
  K2 cc_update:    read label[v] and label_new[v]; write label[v] = label_new[v]; one
     write to the `changed` flag per warp that saw a change.
Label propagation reads labels by neighbour id, not by label value, so every iteration
issues the same addresses (only the `changed` writes differ); the trace is therefore a
single static iteration that the simulator repeats with --iters. The generator also runs
the algorithm and prints how many iterations it needs to converge.

Model assumptions (as in the other model traces): each warp instruction's addresses are
coalesced to distinct 128-byte lines; warps run in lockstep, step by step (for each
neighbour index k, every warp with a vertex of degree > k issues its accesses, in warp
order); no L1, shared memory or SM scheduling.
"""

import argparse
from pathlib import Path

import numpy as np

LINE = 128
WARP = 32
ALIGN = 1 << 16


def align_up(v, a=ALIGN):
    return (v + a - 1) // a * a


def rmat_csr(scale, edge_factor, seed, a=0.57, b=0.19, c=0.19):
    rng = np.random.default_rng(seed)
    n, m = 1 << scale, edge_factor << scale
    src = np.zeros(m, np.int64)
    dst = np.zeros(m, np.int64)
    for bit in range(scale):
        r = rng.random(m)
        go_down = r >= a + b                 # quadrants c or d: source bit = 1
        go_right = ((r >= a) & (r < a + b)) | (r >= a + b + c)   # quadrants b or d: dest bit = 1
        src |= go_down.astype(np.int64) << bit
        dst |= go_right.astype(np.int64) << bit
    perm = rng.permutation(n)
    src, dst = perm[src], perm[dst]
    keep = src != dst
    u = np.concatenate([src[keep], dst[keep]])
    v = np.concatenate([dst[keep], src[keep]])
    key = np.unique(u * n + v)               # sorted by (u, v), duplicates removed
    u, v = key // n, key % n
    row_ptr = np.zeros(n + 1, np.int64)
    np.add.at(row_ptr, u + 1, 1)
    row_ptr = np.cumsum(row_ptr)
    return n, row_ptr, v.astype(np.int64)


def coalesce(groups, lines):
    """Within each (group) keep the first occurrence of each line, preserving order."""
    order = np.lexsort((np.arange(len(lines)), lines, groups))      # by group, line, original position
    g, l = groups[order], lines[order]
    first = np.ones(len(l), bool)
    first[1:] = (g[1:] != g[:-1]) | (l[1:] != l[:-1])
    keep = np.sort(order[first])
    return keep


def build(scale, edge_factor, seed):
    n, row_ptr, col = rmat_csr(scale, edge_factor, seed)
    deg = np.diff(row_ptr)
    rp_base = 0x10000000
    col_base = rp_base + align_up((n + 1) * 4)
    lab_base = col_base + align_up(len(col) * 4)
    new_base = lab_base + align_up(n * 4)
    flag_base = new_base + align_up(n * 4)

    vid = np.arange(n, dtype=np.int64)
    warp = vid // WARP
    nwarps = int(warp[-1]) + 1
    wl = lambda base, idx: (base + idx * 4) // LINE * LINE

    # ---- K1 prologue (step -1): row_ptr[v], row_ptr[v+1], label[v]; all coalesced per warp
    pro = []
    for base, idx in ((rp_base, vid), (rp_base, vid + 1), (lab_base, vid)):
        lines = wl(base, idx)
        keep = coalesce(warp, lines)
        pro.append((warp[keep], lines[keep]))
    # ---- K1 neighbour loop: for each edge e of vertex v at position k: col[e], then label[col[e]]
    v_of_e = np.repeat(vid, deg)
    k_of_e = np.arange(len(col), dtype=np.int64) - np.repeat(row_ptr[:-1], deg)
    w_of_e = v_of_e // WARP
    group = k_of_e * nwarps + w_of_e                 # lockstep: step-major, then warp
    col_lines = wl(col_base, np.arange(len(col), dtype=np.int64))
    gat_lines = wl(lab_base, col)
    kc = coalesce(group, col_lines)
    kg = coalesce(group, gat_lines)
    # order: by group; within a group, col reads before the gather
    g_all = np.concatenate([group[kc], group[kg]])
    l_all = np.concatenate([col_lines[kc], gat_lines[kg]])
    t_all = np.concatenate([np.zeros(len(kc), np.int8), np.ones(len(kg), np.int8)])
    o = np.lexsort((t_all, g_all))
    loop_lines = l_all[o]
    # ---- K1 epilogue: write label_new[v] (coalesced)
    epi_lines = wl(new_base, vid)
    ke = coalesce(warp, epi_lines)

    pro_order = np.argsort(np.concatenate([p[0] for p in pro]), kind="stable")
    pro_lines = np.concatenate([p[1] for p in pro])[pro_order]
    k1a = np.concatenate([pro_lines, loop_lines, epi_lines[ke]])
    k1w = np.concatenate([np.zeros(len(pro_lines) + len(loop_lines), np.uint8), np.ones(len(ke), np.uint8)])

    # ---- K2: per warp: read label[v], read label_new[v], write label[v], write changed flag
    r1, r2 = wl(lab_base, vid), wl(new_base, vid)
    k1_, k2_ = coalesce(warp, r1), coalesce(warp, r2)
    flag = np.full(nwarps, flag_base, np.int64)
    parts = [(warp[k1_], r1[k1_], 0, 0), (warp[k2_], r2[k2_], 0, 1), (warp[k1_], r1[k1_], 1, 2),
             (np.arange(nwarps), flag, 1, 3)]
    gw = np.concatenate([p[0] for p in parts])
    gl = np.concatenate([p[1] for p in parts])
    gwr = np.concatenate([np.full(len(p[0]), p[2], np.uint8) for p in parts])
    gt = np.concatenate([np.full(len(p[0]), p[3], np.int8) for p in parts])
    o2 = np.lexsort((gt, gw))
    k2a, k2w = gl[o2], gwr[o2]

    # ---- run the algorithm to report convergence
    label = vid.copy()
    iters = 0
    while True:
        nb_min = np.minimum.reduceat(label[col], row_ptr[:-1][deg > 0]) if len(col) else label
        new = label.copy()
        new[deg > 0] = np.minimum(label[deg > 0], nb_min)
        iters += 1
        if np.array_equal(new, label) or iters > 200:
            break
        label = new
    comps = len(np.unique(label))
    info = dict(n=n, edges=len(col), lab_mib=n * 4 / 2 ** 20, col_mib=len(col) * 4 / 2 ** 20, iters=iters,
                comps=comps, giant=int(np.bincount(np.unique(label, return_inverse=True)[1]).max()))
    return (k1a.astype(np.uint64), k1w, k2a.astype(np.uint64), k2w.astype(np.uint8)), info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", type=int, default=21, help="log2 of the vertex count")
    ap.add_argument("--edge-factor", type=int, default=4, help="undirected edges per vertex before dedup")
    ap.add_argument("--seed", type=int, default=214)
    ap.add_argument("--out", type=Path, default=None, help="default: cc_rmat<scale>.npz next to this script")
    args = ap.parse_args()
    if args.out is None:
        args.out = Path(__file__).with_name("cc_rmat%d.npz" % args.scale)
    (k1a, k1w, k2a, k2w), info = build(args.scale, args.edge_factor, args.seed)
    for a in (k1a, k2a):
        assert not np.any(a % LINE)
    np.savez_compressed(args.out, k1_addr=k1a, k1_wr=k1w, k2_addr=k2a, k2_wr=k2w)
    print("R-MAT scale %d: %d vertices, %d directed edges; labels %.1f MiB each, col %.1f MiB"
          % (args.scale, info["n"], info["edges"], info["lab_mib"], info["col_mib"]))
    print("label propagation converges in %d iterations (%d components, largest %d vertices)"
          % (info["iters"], info["comps"], info["giant"]))
    print("static trace: K1 %d accesses, K2 %d accesses per iteration" % (len(k1a), len(k2a)))
    print("wrote %s (%.1f MB)" % (args.out, args.out.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
