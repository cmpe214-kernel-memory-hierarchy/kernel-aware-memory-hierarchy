#!/usr/bin/env python3
"""
gen_pagerank_trace.py -- build the two PageRank kernel traces from a graph's CSR arrays
(the proposal's backup plan when NVBit is unavailable).

  K1 (gather): thread-per-vertex, warp = 32 consecutive vertices. Per warp:
       read row_ptr (2 lines), then for each edge slot j: read col_idx lines, read contrib[src] lines
       (distinct 128B lines per warp instruction, in lane order), then write acc (1 line).
  K2 (update): per warp: read acc, rank, outdeg; write rank, contrib (1 line each).

Output .npz: k1_addr,k1_wr,k2_addr,k2_wr (byte addresses, one entry per 128B line per warp instruction).
Limitation: exact warp interleaving across SMs is not modeled (NVBit traces would give that).

  python3 gen_pagerank_trace.py --edges web-Google.txt --out traces/pagerank.npz     # real SNAP graph
  python3 gen_pagerank_trace.py --n 100000 --out traces/pagerank_small.npz           # synthetic
"""
import argparse, os
import numpy as np

LINE_SHIFT = 7          # 128 B lines
ELEM = 4                # int / float


def load_snap(path):
    e = np.loadtxt(path, dtype=np.int64, comments="#")
    ids, inv = np.unique(e.ravel(), return_inverse=True)
    e = inv.reshape(-1, 2)
    return len(ids), e[:, 0], e[:, 1]                 # n, src, dst


def synthetic(n, seed, max_deg=2000):
    rng = np.random.default_rng(seed)
    deg = np.minimum(rng.zipf(2.1, n), max_deg)       # heavy-tailed in-degree
    dst = np.repeat(np.arange(n), deg)
    m = len(dst)
    local = rng.random(m) < 0.5                        # half the edges are near the destination
    src = np.where(local, np.clip(dst + rng.integers(-2000, 2000, m), 0, n - 1),
                   (rng.zipf(1.5, m) - 1) % n)         # the rest point at popular (hub) vertices
    return n, src.astype(np.int64), dst.astype(np.int64)


def build_csr(n, src, dst):
    order = np.argsort(dst, kind="stable")             # pull-based: in-neighbours of each vertex
    col = src[order]
    row_ptr = np.zeros(n + 1, dtype=np.int64)
    np.add.at(row_ptr, dst + 1, 1)
    row_ptr = np.cumsum(row_ptr)
    outdeg = np.bincount(src, minlength=n)
    return row_ptr, col, outdeg


def uniq_in_order(lines):
    _, idx = np.unique(lines, return_index=True)
    return lines[np.sort(idx)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--edges", help="SNAP edge list (e.g. web-Google.txt)")
    ap.add_argument("--n", type=int, default=100000, help="synthetic graph size")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default="traces/pagerank.npz")
    a = ap.parse_args()

    n, src, dst = load_snap(a.edges) if a.edges else synthetic(a.n, a.seed)
    row_ptr, col, outdeg = build_csr(n, src, dst)
    m = len(col)

    def align(x):
        return (x + 4095) // 4096 * 4096
    base, pos = {}, 0x10000000
    for name, size in (("row_ptr", (n + 33) * ELEM), ("col", m * ELEM), ("contrib", n * ELEM),
                       ("acc", n * ELEM), ("rank", n * ELEM), ("outdeg", n * ELEM)):
        base[name] = pos
        pos += align(size)

    L = lambda b, idx: ((b + np.asarray(idx, dtype=np.int64) * ELEM) >> LINE_SHIFT)
    k1, k1w, k2, k2w = [], [], [], []
    nwarps = (n + 31) // 32
    for w in range(nwarps):
        v0 = w * 32
        v1 = min(v0 + 32, n)
        k1.append(np.unique(L(base["row_ptr"], [v0, min(v0 + 32, n)])))     # row_ptr[v0..v1]
        k1w.append(0)
        starts = row_ptr[v0:v1]
        degs = row_ptr[v0 + 1:v1 + 1] - starts
        for j in range(int(degs.max()) if len(degs) else 0):
            idx = starts[degs > j] + j
            k1.append(uniq_in_order(L(base["col"], idx))); k1w.append(0)
            k1.append(uniq_in_order(L(base["contrib"], col[idx]))); k1w.append(0)
        k1.append(np.array([L(base["acc"], v0)])); k1w.append(1)
        for name, wr in (("acc", 0), ("rank", 0), ("outdeg", 0), ("rank", 1), ("contrib", 1)):
            k2.append(np.array([L(base[name], v0)])); k2w.append(wr)

    def flatten(groups, flags):
        addr = np.concatenate(groups).astype(np.uint64) << np.uint64(LINE_SHIFT)
        wr = np.repeat(np.array(flags, dtype=np.uint8), [len(g) for g in groups])
        return addr, wr
    k1a, k1wr = flatten(k1, k1w)
    k2a, k2wr = flatten(k2, k2w)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    np.savez(a.out, k1_addr=k1a, k1_wr=k1wr, k2_addr=k2a, k2_wr=k2wr)
    print("graph: %d vertices, %d edges | K1: %d accesses, K2: %d accesses -> %s"
          % (n, m, len(k1a), len(k2a), a.out))


if __name__ == "__main__":
    main()
