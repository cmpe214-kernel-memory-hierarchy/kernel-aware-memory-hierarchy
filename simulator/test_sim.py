#!/usr/bin/env python3
"""test_sim.py -- run before trusting any result:  python3 test_sim.py"""
import random
import numpy as np
from ctcsim import Sim, IX, NS, PARAM_NAMES, DEFAULT_L2_WAYS, check_accounting, AccountingError
from ref_model import RefSim

LINE = 128

def P(l2_sets=4, num_dc=16, ctc_sets=1, init_k=0,
      write_fetch=0, dirty_in_tag=1, l2_ways=DEFAULT_L2_WAYS):
    # l2_sets, l2_ways, line, dc_line, num_dc, row_lines,
    # ctc_sets, tag_bytes, init_k, write_fetch, dirty_in_tag
    return [
        l2_sets, l2_ways, LINE, 256, num_dc, 8,
        ctc_sets, 32, init_k, write_fetch, dirty_in_tag
    ]

def run(sim, ops):
    """ops: list of ('R'|'W', line_number)"""
    a = np.array([l * LINE for _, l in ops], dtype=np.uint64)
    w = np.array([1 if t == 'W' else 0 for t, _ in ops], dtype=np.uint8)
    sim.run(a, w)

def st(sim, name):
    return int(sim.stats()[IX[name]])

fails = 0
def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("  %-52s got %-6s want %-6s %s" % (name, got, want, "ok" if ok else "FAIL"))

print("Test A: k=0, read lines 0 and 1 (same 256B DRAM-cache line), then re-read 0")
s = Sim(P(init_k=0)); run(s, [('R', 0), ('R', 1), ('R', 0)])
check("tag probes (2 lookups x 32B)", st(s, "tag_probe"), 64)
check("tag updates (k=0: written to DRAM)", st(s, "tag_update"), 32)
check("DRAM data read (second line hits DC)", st(s, "dram_data_rd"), 128)
check("DRAM data write (one 256B fill)", st(s, "dram_data_wr"), 256)
check("SCM read", st(s, "scm_rd"), 256)
check("L2 hits (re-read)", st(s, "l2_rd_hit"), 1)

print("Test B: k=4, same reads -> second lookup is a CTC hit, no probe")
s = Sim(P(init_k=4)); run(s, [('R', 0), ('R', 1)])
check("tag probes", st(s, "tag_probe"), 32)
check("CTC hits", st(s, "ctc_hit"), 1)
check("tag updates (stay dirty in CTC)", st(s, "tag_update"), 0)

print("Test C: dirty data ways flushed when k goes 0 -> 4")
s = Sim(P(init_k=0)); run(s, [('W', 4 * i) for i in range(16)])   # fill all 16 ways of set 0, dirty
check("no traffic yet (write-validate)", st(s, "dram_data_wr"), 0)
s.set_k(4)
check("switch data = 4 dirty lines x 128B", st(s, "switch_data"), 512)
check("dirty lines flushed", st(s, "switch_dirty_lines"), 4)
check("lines not in DRAM cache go to SCM", st(s, "switch_scm_wr"), 512)

print("Test D: dirty CTC tag entry flushed when k goes 4 -> 0")
s = Sim(P(init_k=4)); run(s, [('R', 0)])
s.set_k(0)
check("switch tag = 1 dirty entry x 32B", st(s, "switch_tag"), 32)

print("Test E: L2 eviction of a dirty line goes through a tag lookup")
s = Sim(P(init_k=0)); run(s, [('W', 4 * i) for i in range(17)])   # 17th evicts dirty line 0
check("tag probe for the write-back", st(s, "tag_probe"), 32)
check("write-around to SCM (DC miss)", st(s, "scm_wr"), 128)
check("write-back DC misses", st(s, "wb_dc_miss"), 1)

print("Test F: randomized cross-check, C++ core vs independent Python model")
random.seed(7)
n_cfg = 0
ways_seen = set()
for trial in range(40):
    l2_ways = random.choice([8, 16, 32])
    ways_seen.add(l2_ways)
    p = P(l2_sets=random.choice([2, 4, 8]), num_dc=random.choice([16, 32, 64]),
          ctc_sets=random.choice([1, 2, 3]), init_k=random.choice([0, 1, 2, 4]),
          write_fetch=random.choice([0, 1]), dirty_in_tag=random.choice([0, 1]),
          l2_ways=l2_ways)
    a, b = Sim(p), RefSim(p)
    span = random.choice([40, 120, 400])
    for step in range(12):
        if random.random() < 0.5:
            nk = random.choice([0, 1, 2, 4, 7])
            a.set_k(nk); b.set_k(nk)
        n = random.randint(20, 300)
        ops = [(random.choice('RRW'), random.randrange(span)) for _ in range(n)]
        run(a, ops)
        b.run([l * LINE for _, l in ops], [1 if t == 'W' else 0 for t, _ in ops])
        if random.random() < 0.15:
            a.flush_all(); b.flush_all()
    sa, sb = list(a.stats()), b.st
    if sa != sb or a.dirty_profile() != b.dirty_profile():
        fails += 1
        print("  MISMATCH in trial", trial, [(n_, x, y) for n_, x, y in zip(IX, sa, sb) if x != y])
    n_cfg += 1
print("  %d random configurations compared, all %d counters + dirty profiles" % (n_cfg, NS))
print("  associativities covered:", sorted(ways_seen))

print("Test G: reject an L2 with no data ways at the largest CTC allocation")
try:
    Sim(P(l2_ways=4))
    rejected = False
except ValueError:
    rejected = True
check("four L2 ways rejected because k=4 leaves zero data ways", rejected, True)

print("Test H: end-of-run flush writes back dirty L2 lines and dirty CTC tags")
s = Sim(P(init_k=0)); run(s, [('W', 4 * i) for i in range(3)])     # 3 dirty lines, none in DC
before = s.stats(); s.flush_all(); d = s.stats() - before
check("3 dirty lines -> 3 write-backs (DC miss)", int(d[IX["wb_dc_miss"]]), 3)
check("write-around to SCM = 3 x 128B", int(d[IX["scm_wr"]]), 384)
check("each write-back does a tag lookup (k=0: probe)", int(d[IX["tag_probe"]]), 96)
before = s.stats(); s.flush_all(); d = s.stats() - before
check("second flush adds nothing (lines now clean)", int(d.sum()), 0)
s = Sim(P(init_k=4)); run(s, [('R', 0)])                            # fill -> dirty CTC entry
before = s.stats(); s.flush_all(); d = s.stats() - before
check("dirty CTC entry -> one 32B tag update", int(d[IX["tag_update"]]), 32)

print("Test I: accounting checks pass on random runs and catch corrupted counters")
random.seed(11)
passed = True
for trial in range(30):
    p = P(l2_sets=random.choice([2, 4]), num_dc=random.choice([16, 32]), ctc_sets=random.choice([1, 2]),
          init_k=random.choice([0, 1, 2, 4]), write_fetch=random.choice([0, 1]),
          dirty_in_tag=random.choice([0, 1]), l2_ways=random.choice([8, 16]))
    a = Sim(p)
    for step in range(6):
        before = a.stats()
        a.set_k(random.choice([0, 1, 2, 4]))
        run(a, [(random.choice('RRW'), random.randrange(200)) for _ in range(150)])
        try:
            check_accounting(a.stats() - before, p)
        except AccountingError as e:
            passed = False; print("  unexpected:", e)
check("30 random configs x 6 kernels: all identities hold", passed, True)
s = Sim(P(init_k=0)); before = s.stats(); run(s, [('R', i) for i in range(40)])
d = s.stats() - before
for name in ("tag_probe", "scm_rd", "dram_data_wr", "accesses"):
    bad = d.copy(); bad[IX[name]] += 32
    try:
        check_accounting(bad, P(init_k=0)); caught = False
    except AccountingError:
        caught = True
    check("corrupted %s is detected" % name, caught, True)

print("Test J: L2 matches pycachesim (third-party simulator) exactly with the CTC off")
try:
    from cachesim import Cache, CacheSimulator, MainMemory
except ImportError:
    Cache = None
    print("  SKIPPED: pycachesim not installed (pip install pycachesim)")
if Cache is not None:
    random.seed(13)
    agree = 0
    for trial in range(60):
        sets, ways = random.choice([1, 2, 4, 8]), random.choice([8, 16, 32])
        ops = [(random.choice('RRW'), random.randrange(random.choice([40, 120, 400]))) for _ in range(400)]
        a = Sim(P(l2_sets=sets, l2_ways=ways, init_k=0)); run(a, ops)
        before = a.stats(); a.flush_all(); fl = a.stats() - before; sa = a.stats()
        mem = MainMemory(); c = Cache("L2", sets, ways, LINE, "LRU", write_back=True, write_allocate=True)
        mem.load_to(c); mem.store_from(c); ps = CacheSimulator(c, mem)
        for t, l in ops:                       # pycachesim store hits skip LRU: replay W as load+store
            ps.load(l * LINE, length=1)
            if t == 'W':
                ps.store(l * LINE, length=1)
        cs = c.stats(); ev = cs["EVICT_count"]; ps.force_write_back()
        wb = lambda v: int(v[IX["wb_dc_hit"]] + v[IX["wb_dc_miss"]])
        ours_ = (int(sa[IX["l2_rd_hit"]] + sa[IX["l2_wr_hit"]]), int(sa[IX["l2_rd_miss"]] + sa[IX["l2_wr_miss"]]),
                 wb(sa) - wb(fl), wb(fl))
        theirs_ = (cs["HIT_count"], cs["MISS_count"], ev, c.stats()["EVICT_count"] - ev)
        agree += ours_ == theirs_
    check("60 random caches: hits, misses, dirty evictions, flush", agree, 60)

print("Test K: flush-only control equals the plain pair when k1 == k2, and flushes data ways when k grows")
from ctcsim import Trace, make_warm, run_pair, run_flush_control
random.seed(17)
mk = lambda n: (np.array([random.randrange(300) * LINE for _ in range(n)], np.uint64),
                np.array([random.random() < 0.3 for _ in range(n)], np.uint8))
k1a, k1w = mk(500); k2a, k2w = mk(200)
tr = Trace(k1a, k1w, k2a, k2w, do_dedupe=False)
p = P(l2_sets=4, num_dc=32, ctc_sets=2, init_k=4, l2_ways=16)
for k in (0, 1, 2, 4):
    w = make_warm(p, tr)
    same = np.array_equal(run_pair(w, tr, k, k, 6), run_flush_control(w, tr, k, k, 6))
    check("control(%d,%d) == pair(%d,%d)" % (k, k, k, k), same, True)
w = make_warm(p, tr)
ctrl = run_flush_control(w, tr, 0, 2, 6)
check("control(0,2): dirty data lines flushed on k growth", bool(ctrl[1:, 1, IX["switch_dirty_lines"]].sum() > 0), True)
check("control(0,2): no CTC hits (CTC stays at 0 ways)", int(ctrl[:, :, IX["ctc_hit"]].sum()), 0)

print("Test L: improved policy (same-window) is independent of trial order and keeps the books balanced")
from ctcsim import run_ours_v2
random.seed(19)
it_tr = []
for it in range(10):                      # dynamic trace: iterations of very different size
    n1 = random.choice([20, 200, 900]); n2 = random.choice([30, 300])
    it_tr.append((mk(n1), mk(n2)))
dyn = Trace(np.array([x[0][0] for x in it_tr], dtype=object), np.array([x[0][1] for x in it_tr], dtype=object),
            np.array([x[1][0] for x in it_tr], dtype=object), np.array([x[1][1] for x in it_tr], dtype=object),
            do_dedupe=False)
p = P(l2_sets=4, num_dc=32, ctc_sets=2, init_k=4, l2_ways=16)
for ae in (0, 3):
    w = make_warm(p, dyn)
    fo, fk, fp, _ = run_ours_v2(w, dyn, 10, mode="sw", order=(0, 1, 2, 4), adapt_every=ae)
    ro, rk, rp, _ = run_ours_v2(w, dyn, 10, mode="sw", order=(4, 2, 1, 0), adapt_every=ae)
    check("adapt_every=%d: forward picks == reverse picks" % ae, fp == rp, True)
    check("adapt_every=%d: forward traffic == reverse traffic" % ae, bool(np.array_equal(fo, ro)), True)
w = make_warm(p, dyn); info = {}
run_ours_v2(w, dyn, 10, mode="sw", adapt_every=3, switch_margin=10.0, info=info)
check("a huge switch margin keeps the incumbent in every phase",
      all(d.startswith("kept") or d == "best" for d in info["decisions"]) and
      sum(d.startswith("kept") for d in info["decisions"]) >= 1, True)

print("Test M: Ours-SW reported traffic is exactly the real execution (no profiling traffic leaks in)")
from ctcsim import run_kernel
for ae in (0, 3):
    w = make_warm(p, dyn)
    out, ks_, picks_, _ = run_ours_v2(w, dyn, 10, mode="sw", adapt_every=ae)
    s_ = w.clone(); replay = np.zeros_like(out)
    for it in range(10):                  # replay only the sizes the real cache used
        kerns = dyn.at(it)
        replay[it, 0] = run_kernel(s_, int(ks_[it][0]), kerns[0])
        replay[it, 1] = run_kernel(s_, int(ks_[it][1]), kerns[1])
    check("adapt_every=%d: output == replay of the executed sizes" % ae, bool(np.array_equal(out, replay)), True)
tiny = Trace(np.array([0, LINE], np.uint64), np.zeros(2, np.uint8),
             np.array([2 * LINE], np.uint64), np.zeros(1, np.uint8), do_dedupe=False)
w = make_warm(p, tiny); info = {}
_, _, tp, _ = run_ours_v2(w, tiny, 6, mode="sw", info=info)
check("all candidates tie -> keep the incumbent (4,4), window capped", (tp, info["windows"][0][1] <= 6),
      ([(4, 4)], True))

print("Test N: pair-aware variant (Ours-SWP) is order-independent and leak-free")
for ae in (0, 3):
    w = make_warm(p, dyn)
    fo, fk, fp, _ = run_ours_v2(w, dyn, 10, mode="pair", order=(0, 1, 2, 4), adapt_every=ae)
    ro, rk, rp, _ = run_ours_v2(w, dyn, 10, mode="pair", order=(4, 2, 1, 0), adapt_every=ae)
    check("adapt_every=%d: forward picks == reverse picks" % ae, fp == rp, True)
    check("adapt_every=%d: forward traffic == reverse traffic" % ae, bool(np.array_equal(fo, ro)), True)
    s_ = w.clone(); replay = np.zeros_like(fo)
    for it in range(10):
        kerns = dyn.at(it)
        replay[it, 0] = run_kernel(s_, int(fk[it][0]), kerns[0])
        replay[it, 1] = run_kernel(s_, int(fk[it][1]), kerns[1])
    check("adapt_every=%d: output == replay of the executed sizes" % ae, bool(np.array_equal(fo, replay)), True)
w = make_warm(p, dyn); info = {}
fo, fk, fp, _ = run_ours_v2(w, dyn, 10, mode="pair", skip_warmup=1, info=info)
check("warm-up iteration runs the incumbent (4,4) and is not profiled",
      (tuple(fk[0]), info["windows"][0][0]), ((4, 4), 1))

print("Test O: offset-format trace files load exactly like object-array files")
import os, tempfile
from ctcsim import run_pair
with tempfile.TemporaryDirectory() as td:
    f_obj, f_off = os.path.join(td, "obj.npz"), os.path.join(td, "off.npz")
    np.savez(f_obj, k1_addr=np.array([x[0][0] for x in it_tr], dtype=object),
             k1_wr=np.array([x[0][1] for x in it_tr], dtype=object),
             k2_addr=np.array([x[1][0] for x in it_tr], dtype=object),
             k2_wr=np.array([x[1][1] for x in it_tr], dtype=object))
    flat = {}
    for j, k in enumerate(("k1", "k2")):
        flat[k + "_addr"] = np.concatenate([x[j][0] for x in it_tr]).astype(np.uint64)
        flat[k + "_wr"] = np.concatenate([x[j][1] for x in it_tr]).astype(np.uint8)
        flat[k + "_off"] = np.concatenate([[0], np.cumsum([len(x[j][0]) for x in it_tr])]).astype(np.int64)
    np.savez(f_off, phase=np.zeros(len(it_tr), np.int64), **flat)
    t_obj, t_off = Trace.load(f_obj, do_dedupe=False), Trace.load(f_off, do_dedupe=False)
    check("offset file: same iteration count", t_off.iterations, t_obj.iterations)
    check("offset file: identical accesses in every iteration",
          all(np.array_equal(a[j][0], b[j][0]) and np.array_equal(a[j][1], b[j][1])
              for a, b in zip(t_obj.k, t_off.k) for j in (0, 1)), True)
    w1, w2 = make_warm(p, t_obj), make_warm(p, t_off)
    check("offset file: identical traffic for pair (1,2)",
          bool(np.array_equal(run_pair(w1, t_obj, 1, 2, 10), run_pair(w2, t_off, 1, 2, 10))), True)
    bad = dict(flat); bad["k2_off"] = flat["k2_off"][:-1]
    np.savez(f_off, **bad)
    try:
        Trace.load(f_off); ok = False
    except ValueError:
        ok = True
    check("offset file: a truncated offset array is rejected", ok, True)

print("\nRESULT:", "ALL TESTS PASSED" if fails == 0 else "%d FAILED" % fails)
raise SystemExit(1 if fails else 0)
