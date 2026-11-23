#!/usr/bin/env python3
"""Cross-check the simulator's L2 against pycachesim, an independent third-party cache simulator.

With the CTC disabled (k = 0, every L2 way holds data) our L2 is an ordinary
set-associative, write-back, write-allocate, LRU cache. pycachesim models the
same cache, so on the same line stream every count must match EXACTLY:

  * L2 hits and misses
  * dirty evictions (write-backs to the next level)
  * write-backs from an end-of-run flush

Differences that do not affect these counts: our write miss allocates without
fetching (write-validate) while pycachesim fetches; that changes next-level
read traffic, which is not compared here.

Usage:
  pip install pycachesim
  env -u LD_LIBRARY_PATH python3 tools/check_l2_pycachesim.py \
      --trace workloads/spmv/spmv_32768.npz --iters 3
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "simulator"))

from ctcsim import IX, MB, DEFAULT_L2_WAYS, Sim, Trace, build_params  # noqa: E402



def ours(params, trace, iters):
    s = Sim(params)
    s.set_k(0)
    for it in range(iters):
        for addr, wr in trace.at(it):
            s.run(addr, wr)
    before = s.stats()
    s.flush_all()
    fl = s.stats() - before
    st = s.stats()
    g = lambda n: int(st[IX[n]])
    return {
        "hits": g("l2_rd_hit") + g("l2_wr_hit"), "misses": g("l2_rd_miss") + g("l2_wr_miss"),
        "dirty evictions": int(st[IX["wb_dc_hit"]] + st[IX["wb_dc_miss"]] - fl[IX["wb_dc_hit"]]
                               - fl[IX["wb_dc_miss"]]),
        "end-of-run flush write-backs": int(fl[IX["wb_dc_hit"]] + fl[IX["wb_dc_miss"]]),
    }


def theirs(sets, ways, line, trace, iters):
    """Replay the same line stream through pycachesim.

    pycachesim 0.3.1 does not refresh LRU recency on a store hit (verified:
    R0 R1 W0 R2 then R0 misses in a 1-set, 2-way cache). Textbook LRU, and our
    model, do refresh it. So each write is replayed as load+store: the load
    refreshes recency (or allocates on a miss), the store marks the line dirty.
    pycachesim then counts a hit or miss for every access on the load path.
    """
    from cachesim import Cache, CacheSimulator, MainMemory
    mem = MainMemory()
    l2 = Cache("L2", sets, ways, line, "LRU", write_back=True, write_allocate=True)
    mem.load_to(l2)
    mem.store_from(l2)
    sim = CacheSimulator(l2, mem)
    load, store = sim.load, sim.store
    for it in range(iters):
        for addr, wr in trace.at(it):
            lines = ((addr // line) * line).tolist()
            for a, w in zip(lines, wr.tolist()):
                load(a, length=1)
                if w:
                    store(a, length=1)
    st = l2.stats()
    evict = st["EVICT_count"]
    sim.force_write_back()
    return {
        "hits": st["HIT_count"], "misses": st["MISS_count"],
        "dirty evictions": evict,
        "end-of-run flush write-backs": l2.stats()["EVICT_count"] - evict,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--iters", type=int, default=3)
    ap.add_argument("--l2-mb", type=float, default=4.0)
    ap.add_argument("--l2-ways", type=int, default=DEFAULT_L2_WAYS)
    ap.add_argument("--no-dedupe", action="store_true")
    a = ap.parse_args()

    trace = Trace.load(a.trace, not a.no_dedupe)
    params = build_params(trace.footprint_bytes(), l2_bytes=int(a.l2_mb * MB), l2_ways=a.l2_ways, init_k=0)
    sets, ways, line = params[0], params[1], params[2]
    print("L2 %.2f MiB = %d sets x %d ways x %d B, LRU, write-back; CTC off (k=0); %d iterations"
          % (a.l2_mb, sets, ways, line, a.iters))
    o = ours(params, trace, a.iters)
    t = theirs(sets, ways, line, trace, a.iters)
    print("%-30s %14s %14s  %s" % ("count", "ours", "pycachesim", "match"))
    ok = True
    for key in o:
        m = o[key] == t[key]
        ok &= m
        print("%-30s %14d %14d  %s" % (key, o[key], t[key], "yes" if m else "NO"))
    print("RESULT: %s" % ("EXACT MATCH" if ok else "MISMATCH"))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
