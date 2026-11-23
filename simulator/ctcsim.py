#!/usr/bin/env python3
"""
ctcsim.py -- kernel-aware L2/CTC partitioning study (functional traffic model).

Policies compared (all start from the same warmed-up cache state):
  Fixed-0/1/2/4      one CTC size for the whole run
  Best fixed         best of the four fixed sizes
  Per-kernel oracle  tries all 16 (K1,K2) pairs, with real switch costs, keeps the best
  Ours               trial iterations (0,1,2,4 ways), then picks the best (k1,k2) pair using
                     T1(k1)+T2(k2)+S(K1->K2)+S(K2->K1)

Usage:
  python3 ctcsim.py --trace traces/pagerank.npz --iters 50 --jobs 4 --out results
"""
import argparse, csv, ctypes, itertools, json, os, shutil, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_L2_WAYS = 16
SIZES = (0, 1, 2, 4)

STAT_NAMES = ["l2_rd_hit", "l2_rd_miss", "l2_wr_hit", "l2_wr_miss",
              "ctc_hit", "ctc_miss", "dc_hit", "dc_miss", "wb_dc_hit", "wb_dc_miss",
              "dram_data_rd", "dram_data_wr", "tag_probe", "tag_update",
              "switch_data", "switch_tag", "switch_dirty_lines", "switch_dirty_tags",
              "scm_rd", "scm_wr", "switch_scm_wr", "accesses"]
IX = {n: i for i, n in enumerate(STAT_NAMES)}
NS = len(STAT_NAMES)
PARAM_NAMES = ["l2_sets", "l2_ways", "line", "dc_line", "num_dc", "row_lines", "ctc_sets",
               "tag_bytes", "init_k", "write_fetch", "dirty_in_tag"]

# ----------------------------------------------------------------------------- library
_LIB = None

BUILD_RECIPE = "g++ -O2 -std=c++11 -shared -fPIC; clean env v3"

# Variables that make the system g++ build against, or embed a run path to, another
# toolchain's libraries (e.g. a GCC 4.5.1 install exported in ~/.bashrc). LD_RUN_PATH in
# particular is baked into libctc.so as RUNPATH, after which the library loads that
# toolchain's old libstdc++.so.6 even when LD_LIBRARY_PATH is unset.
_TOOLCHAIN_VARS = ("LD_LIBRARY_PATH", "LD_RUN_PATH", "LIBRARY_PATH", "LD_PRELOAD", "CPATH",
                   "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "GCC_EXEC_PREFIX", "COMPILER_PATH")


def _build_env():
    env = dict(os.environ)
    for v in _TOOLCHAIN_VARS:
        env.pop(v, None)
    return env


def _lib():
    global _LIB
    if _LIB is not None:
        return _LIB
    so = os.path.join(HERE, "libctc.so")
    src = os.path.join(HERE, "ctc_core.cpp")
    # Rebuild unless the stamp file says this exact libctc.so was built from this exact
    # source with this build recipe. Hashing the library itself catches a prebuilt or
    # git-restored libctc.so that is newer than the source but was built from old code.
    import hashlib
    stamp = so + ".srchash"
    sha = lambda b: hashlib.sha1(b).hexdigest()
    with open(src, "rb") as f:
        src_hash = sha(f.read() + BUILD_RECIPE.encode())
    so_hash = None
    if os.path.exists(so):
        with open(so, "rb") as f:
            so_hash = sha(f.read())
    recorded = open(stamp).read().split() if os.path.exists(stamp) else []
    if recorded != [src_hash, str(so_hash)]:
        cxx = "/usr/bin/g++" if os.path.exists("/usr/bin/g++") else (shutil.which("g++") or "g++")
        tmp = "%s.%d.tmp" % (so, os.getpid())
        subprocess.check_call([cxx, "-O2", "-std=c++11", "-shared", "-fPIC", "-o", tmp, src],
                              env=_build_env())
        os.replace(tmp, so)               # atomic: parallel workers never load a half-written file
        with open(so, "rb") as f:
            so_hash = sha(f.read())
        with open(stamp, "w") as f:
            f.write("%s %s\n" % (src_hash, so_hash))
    L = ctypes.CDLL(so)
    L.sim_new.restype = ctypes.c_void_p
    L.sim_new.argtypes = [ctypes.POINTER(ctypes.c_longlong)]
    L.sim_clone.restype = ctypes.c_void_p
    L.sim_clone.argtypes = [ctypes.c_void_p]
    L.sim_free.argtypes = [ctypes.c_void_p]
    L.sim_set_k.argtypes = [ctypes.c_void_p, ctypes.c_int]
    L.sim_get_k.restype = ctypes.c_int
    L.sim_get_k.argtypes = [ctypes.c_void_p]
    L.sim_run.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint64),
                          ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint64]
    L.sim_stats.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint64)]
    L.sim_dirty_profile.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32),
                                    ctypes.POINTER(ctypes.c_uint32)]
    L.sim_flush_all.argtypes = [ctypes.c_void_p]
    assert L.sim_nstats() == NS and L.sim_nparams() == len(PARAM_NAMES), "core/driver mismatch"
    _LIB = L
    return L


class Sim:
    def __init__(self, params, _handle=None):
        self.params = list(params)
        ways = int(self.params[PARAM_NAMES.index("l2_ways")])
        if ways <= max(SIZES):
            raise ValueError(
                f"l2_ways must be greater than the largest CTC allocation ({max(SIZES)})"
            )
        L = _lib()
        if _handle is None:
            arr = (ctypes.c_longlong * len(self.params))(*self.params)
            _handle = L.sim_new(arr)
        self.h = _handle

    def clone(self):
        return Sim(self.params, _lib().sim_clone(self.h))

    def set_k(self, k):
        _lib().sim_set_k(self.h, int(k))

    @property
    def k(self):
        return _lib().sim_get_k(self.h)

    def run(self, addr, wr):
        a = np.ascontiguousarray(addr, dtype=np.uint64)
        w = np.ascontiguousarray(wr, dtype=np.uint8)
        _lib().sim_run(self.h, a.ctypes.data_as(ctypes.POINTER(ctypes.c_uint64)),
                       w.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), len(a))

    def stats(self):
        out = (ctypes.c_uint64 * NS)()
        _lib().sim_stats(self.h, out)
        return np.array(list(out), dtype=np.int64)

    def dirty_profile(self):
        ways = int(self.params[PARAM_NAMES.index("l2_ways")])
        d = (ctypes.c_uint32 * ways)(); c = (ctypes.c_uint32 * ways)()
        _lib().sim_dirty_profile(self.h, d, c)
        return list(d), list(c)

    def flush_all(self):
        """Write back all dirty L2 data lines and dirty CTC tag entries."""
        _lib().sim_flush_all(self.h)

    def __del__(self):
        try:
            _lib().sim_free(self.h)
        except Exception:
            pass

# ----------------------------------------------------------------------------- traces
def dedupe(addr, wr, line=128):
    """Drop back-to-back repeats of the same (line, rw): a coalescing proxy. Traffic-neutral."""
    ln = addr >> int(np.log2(line))
    keep = np.ones(len(addr), dtype=bool)
    keep[1:] = (ln[1:] != ln[:-1]) | (wr[1:] != wr[:-1])
    return addr[keep], wr[keep]


def parse_text_trace(path):
    """Text trace: one access per line, 'R 0x7f00..' or 'W 12345' (hex with 0x, else decimal)."""
    a, w = [], []
    with open(path) as f:
        for ln in f:
            p = ln.split()
            if len(p) < 2 or p[0][0] not in "RrWw":
                continue
            w.append(1 if p[0] in "Ww" else 0)
            a.append(int(p[1], 16) if p[1].lower().startswith("0x") else int(p[1]))
    return np.array(a, dtype=np.uint64), np.array(w, dtype=np.uint8)


def split_offsets(z, k):
    """Split <k>_addr/<k>_wr into per-iteration object arrays using <k>_off."""
    if k + "_off" not in z.files:
        raise ValueError("trace has offsets for one kernel but not for %s" % k)
    addr, wr, off = z[k + "_addr"], z[k + "_wr"], np.asarray(z[k + "_off"], np.int64)
    if (len(off) < 2 or off[0] != 0 or off[-1] != len(addr) or len(addr) != len(wr)
            or np.any(np.diff(off) < 0)):
        raise ValueError("%s_off is not a valid offset array for %d accesses" % (k, len(addr)))
    n = len(off) - 1
    a_obj, w_obj = np.empty(n, dtype=object), np.empty(n, dtype=object)
    for i in range(n):
        a_obj[i] = addr[off[i]:off[i + 1]]
        w_obj[i] = wr[off[i]:off[i + 1]]
    return a_obj, w_obj


class Trace:
    """One static trace or a sequence of per-iteration K1/K2 traces.

    Static files contain four ordinary arrays.  Dynamic files contain four
    one-dimensional object arrays; each object is the access array for one
    iteration.  This keeps variable numbers of accesses per iteration while
    preserving the same four field names.
    """
    def __init__(self, k1a, k1w, k2a, k2w, do_dedupe=True, line=128):
        def unpack(a, w):
            dynamic = isinstance(a, np.ndarray) and a.dtype == object
            aa = list(a) if dynamic else [a]
            ww = list(w) if dynamic else [w]
            if len(aa) != len(ww):
                raise ValueError("address/write iteration counts do not match")
            out = []
            for av, wv in zip(aa, ww):
                av = np.asarray(av, np.uint64)
                wv = np.asarray(wv, np.uint8)
                if len(av) != len(wv):
                    raise ValueError("address and write arrays differ in length")
                if do_dedupe:
                    av, wv = dedupe(av, wv, line)
                out.append((np.ascontiguousarray(av, np.uint64),
                            np.ascontiguousarray(wv, np.uint8)))
            return out
        self.k = list(zip(unpack(k1a, k1w), unpack(k2a, k2w)))
        if not self.k:
            raise ValueError("trace contains no iterations")

    @property
    def dynamic(self):
        return len(self.k) > 1

    @property
    def iterations(self):
        return len(self.k)

    def at(self, it):
        if it >= len(self.k) and self.dynamic:
            raise ValueError("--iters exceeds the number of iterations in the dynamic trace")
        return self.k[it % len(self.k)]

    @staticmethod
    def load(path, do_dedupe=True):
        """Load a trace file in any of the three supported layouts.

        - static: k1_addr, k1_wr, k2_addr, k2_wr are plain arrays (one iteration);
        - dynamic, object arrays: each element is one iteration's array;
        - dynamic, offsets: plain arrays plus k1_off/k2_off, where iteration i is
          [off[i], off[i+1]) (the layout used by the coloring and video traces).
        Extra fields such as phase/phase_names are ignored.
        """
        z = np.load(path, allow_pickle=True)
        if "k1_off" in z.files or "k2_off" in z.files:
            fields = [split_offsets(z, k) for k in ("k1", "k2")]
            if len(fields[0][0]) != len(fields[1][0]):
                raise ValueError("K1 and K2 offsets give different iteration counts (%d vs %d)"
                                 % (len(fields[0][0]), len(fields[1][0])))
            return Trace(fields[0][0], fields[0][1], fields[1][0], fields[1][1], do_dedupe)
        return Trace(z["k1_addr"], z["k1_wr"], z["k2_addr"], z["k2_wr"], do_dedupe)

    def footprint_bytes(self, line=128):
        all_addr = [a for it in self.k for a, _ in it]
        lines = np.unique(np.concatenate(all_addr) >> int(np.log2(line))) if any(map(len, all_addr)) else []
        return int(len(lines)) * line


def build_params(footprint, l2_bytes=4 << 20, l2_ways=DEFAULT_L2_WAYS,
                 line=128, dc_line=256, row_bytes=2048, tag_bytes=32,
                 dc_ratio=0.375, write_fetch=0, dirty_in_tag=1, init_k=4):
    if l2_ways <= max(SIZES):
        raise ValueError(
            f"l2_ways must be greater than the largest CTC allocation ({max(SIZES)})"
        )
    row_lines = row_bytes // dc_line
    num_dc = int(dc_ratio * footprint) // dc_line
    num_dc = max(row_lines, (num_dc // row_lines) * row_lines)
    num_rows = num_dc // row_lines
    ctc_sets = -(-num_rows // l2_ways)
    return [l2_bytes // (l2_ways * line), l2_ways, line, dc_line, num_dc, row_lines, ctc_sets,
            tag_bytes, init_k, write_fetch, dirty_in_tag]

# ----------------------------------------------------------------------------- running
# ----------------------------------------------------------------------------- accounting checks
class AccountingError(RuntimeError):
    """A traffic counter identity failed: the simulator's numbers cannot be trusted."""


def check_accounting(d, params, where="", flush=False):
    """Check counter identities on a stats delta `d` (any span of simulation).

    Every byte bucket must be explained by the event counters that produce it.
    Raises AccountingError (never stripped by python -O). `flush=True` relaxes
    the one identity an end-of-run flush legitimately breaks: write-backs
    without a triggering L2 miss.
    """
    P = dict(zip(PARAM_NAMES, params))
    line, dcl, tagb = P["line"], P["dc_line"], P["tag_bytes"]
    g = lambda n: int(d[IX[n]])
    l2_miss = g("l2_rd_miss") + g("l2_wr_miss")
    fills = g("l2_rd_miss") + (g("l2_wr_miss") if P["write_fetch"] else 0)
    wbs = g("wb_dc_hit") + g("wb_dc_miss")
    dirty_victim_rd = g("dram_data_rd") - line * g("dc_hit")
    checks = [
        ("no negative counter", bool((np.asarray(d) >= 0).all())),
        ("accesses == L2 hits + misses",
         g("accesses") == g("l2_rd_hit") + g("l2_rd_miss") + g("l2_wr_hit") + g("l2_wr_miss")),
        ("DRAM-cache lookups == L2 fills", g("dc_hit") + g("dc_miss") == fills),
        ("tag lookups == DC lookups + write-backs",
         g("ctc_hit") + g("ctc_miss") == g("dc_hit") + g("dc_miss") + wbs),
        ("tag probe bytes == tag_bytes x CTC misses", g("tag_probe") == tagb * g("ctc_miss")),
        ("SCM read bytes == dc_line x DC misses", g("scm_rd") == dcl * g("dc_miss")),
        ("DRAM data write == fills + write-back hits",
         g("dram_data_wr") == dcl * g("dc_miss") + line * g("wb_dc_hit")),
        ("dirty-victim DRAM reads == their SCM writes",
         dirty_victim_rd >= 0 and dirty_victim_rd == g("scm_wr") - line * g("wb_dc_miss")),
        ("switch data bytes == line x dirty lines", g("switch_data") == line * g("switch_dirty_lines")),
        ("switch tag bytes == tag_bytes x dirty tags", g("switch_tag") == tagb * g("switch_dirty_tags")),
        ("switch SCM writes <= switch data", g("switch_scm_wr") <= g("switch_data")
         and g("switch_scm_wr") % line == 0),
    ]
    if not flush:
        checks.append(("write-backs <= L2 misses", wbs <= l2_miss))
    bad = [name for name, ok in checks if not ok]
    if bad:
        raise AccountingError("accounting check failed%s: %s | %s" % (
            (" (" + where + ")") if where else "", "; ".join(bad),
            {n: int(v) for n, v in zip(STAT_NAMES, d) if v}))


def check_conservation(sim, start_stats, out, where=""):
    """Per-kernel deltas must add up to the state's total change (nothing lost or double counted)."""
    total = sim.stats() - start_stats
    summed = out.sum(axis=(0, 1))
    if not np.array_equal(total, summed):
        diff = {n: int(t - u) for n, t, u in zip(STAT_NAMES, total, summed) if t != u}
        raise AccountingError("conservation check failed (%s): state total - sum of deltas = %s" % (where, diff))


def end_flush_delta(sim):
    """Traffic an end-of-run flush would add, measured on a clone (the state itself is untouched)."""
    c = sim.clone()
    before = c.stats()
    c.flush_all()
    d = c.stats() - before
    check_accounting(d, sim.params, "end-of-run flush", flush=True)
    return d


def run_kernel(sim, k, kern):
    """Switch to CTC size k (cost goes to the switch counters), replay one kernel, return stats delta."""
    before = sim.stats()
    sim.set_k(k)
    sim.run(*kern)
    d = sim.stats() - before
    check_accounting(d, sim.params, "k=%d, %d accesses" % (k, len(kern[0])))
    return d


def dram_noswitch(d):
    return int(d[IX["dram_data_rd"]] + d[IX["dram_data_wr"]] + d[IX["tag_probe"]] + d[IX["tag_update"]])


def make_warm(params, trace):
    """One iteration with 4 CTC ways (the paper's setting) fills the caches. Excluded from results."""
    s = Sim(params)
    s.set_k(params[PARAM_NAMES.index("init_k")])
    for kern in trace.at(0):
        s.run(*kern)
    return s


def run_flush_control(warm, trace, k1, k2, n_iter, info=None):
    """Control for a (k1,k2) pair: reproduce its L2 data-way flushes without its tag-cache benefit.

    Both kernels run at base = min(k1,k2) CTC ways. Wherever the real pair grows the CTC
    (base -> larger k before a kernel), the control switches to that k and straight back to
    base, which flushes exactly the same data ways (dirty lines written back, charged to the
    switch bucket) but leaves the extra CTC ways empty. If this control matches the pair's
    traffic, the pair's gain comes from flushing L2 ways, not from caching more tags.
    """
    base = min(k1, k2)
    s = warm.clone()
    start = s.stats()
    out = np.zeros((n_iter, 2, NS), dtype=np.int64)
    for it in range(n_iter):
        kerns = trace.at(it)
        for j, (k_this, k_prev) in enumerate(((k1, k2), (k2, k1))):
            before = s.stats()
            if k_this > base and (it > 0 or j > 0) and k_prev < k_this:
                s.set_k(k_this)          # flush the same data ways the real switch would
            s.set_k(base)
            s.run(*kerns[j])
            d = s.stats() - before
            check_accounting(d, s.params, "flush control k=%d" % base)
            out[it, j] = d
    check_conservation(s, start, out, "flush control %d,%d" % (k1, k2))
    if info is not None:
        info["end_flush"] = end_flush_delta(s)
    return out


def run_pair(warm, trace, k1, k2, n_iter, info=None):
    s = warm.clone()
    start = s.stats()
    out = np.zeros((n_iter, 2, NS), dtype=np.int64)
    for it in range(n_iter):
        kerns = trace.at(it)
        out[it, 0] = run_kernel(s, k1, kerns[0])
        out[it, 1] = run_kernel(s, k2, kerns[1])
    check_conservation(s, start, out, "pair %d,%d" % (k1, k2))
    if info is not None:
        info["end_flush"] = end_flush_delta(s)
    return out


def est_switch(profile, kfrom, kto, line_bytes, tag_bytes):
    """Estimated write-back bytes of a kernel-boundary switch kfrom -> kto from a trial-end dirty profile."""
    data16, ctc16 = profile
    ways = len(data16)
    if kto > kfrom:
        return sum(data16[ways - kto:ways - kfrom]) * line_bytes
    if kto < kfrom:
        return sum(ctc16[kto:kfrom]) * tag_bytes
    return 0


def run_ours(warm, trace, n_iter, order=SIZES, sizes=SIZES, adapt_every=0, info=None):
    """Adaptive policy with independent profiling trials.

    Each candidate CTC size is measured from the same cache-state snapshot
    at the beginning of the phase. The separate state s replays the actual
    exploration sequence so trial traffic and real switch costs remain in
    the reported all-iteration results.
    """
    P = warm.params
    line_bytes = P[PARAM_NAMES.index("line")]
    tag_bytes = P[PARAM_NAMES.index("tag_bytes")]

    # Actual execution state.
    s = warm.clone()
    start = s.stats()

    out = np.zeros((n_iter, 2, NS), dtype=np.int64)
    ks = np.zeros((n_iter, 2), dtype=np.int64)

    if adapt_every <= 0:
        adapt_every = n_iter

    picks, tables = [], []

    for phase_start in range(0, n_iter, adapt_every):
        phase_end = min(n_iter, phase_start + adapt_every)

        # All profiling candidates in this phase start here.
        phase_base = s.clone()

        T1, T2 = {}, {}
        prof1, prof2 = {}, {}

        trial_count = min(len(order), phase_end - phase_start)

        for j, kk in enumerate(order[:trial_count]):
            it = phase_start + j
            kerns = trace.at(it)

            # Independent profiling state for this candidate.
            trial_state = phase_base.clone()

            trial_k1 = run_kernel(trial_state, kk, kerns[0])
            prof1[kk] = trial_state.dirty_profile()

            trial_k2 = run_kernel(trial_state, kk, kerns[1])
            prof2[kk] = trial_state.dirty_profile()

            T1[kk] = dram_noswitch(trial_k1)
            T2[kk] = dram_noswitch(trial_k2)

            # Actual exploration sequence. This preserves the real
            # trial traffic and switching costs in the output.
            out[it, 0] = run_kernel(s, kk, kerns[0])
            out[it, 1] = run_kernel(s, kk, kerns[1])
            ks[it] = (kk, kk)

        if not T1:
            break

        table = []
        available = tuple(T1)

        for k1, k2 in itertools.product(available, available):
            s12 = (
                est_switch(prof1[k1], k1, k2, line_bytes, tag_bytes)
                if k1 != k2 else 0
            )
            s21 = (
                est_switch(prof2[k2], k2, k1, line_bytes, tag_bytes)
                if k1 != k2 else 0
            )

            table.append((
                T1[k1] + T2[k2] + s12 + s21,
                k1 + k2,
                k1,
                k2,
                T1[k1],
                T2[k2],
                s12,
                s21,
            ))

        table.sort()

        best = table[0]
        k1, k2 = best[2], best[3]

        picks.append((k1, k2))
        tables.append(table)

        # Run the selected pair for the remaining iterations in this phase.
        for it in range(phase_start + trial_count, phase_end):
            kerns = trace.at(it)

            out[it, 0] = run_kernel(s, k1, kerns[0])
            out[it, 1] = run_kernel(s, k2, kerns[1])
            ks[it] = (k1, k2)

    check_conservation(s, start, out, "ours order=%s" % (tuple(order),))
    if info is not None:
        info["end_flush"] = end_flush_delta(s)
    return out, ks, picks, tables


def _score_table(T1, T2, prof1, prof2, sizes, line_bytes, tag_bytes):
    """Score every (k1,k2): steady per-iteration cost = T1(k1) + T2(k2) + both kernel-boundary switches."""
    table = []
    for k1, k2 in itertools.product(sizes, sizes):
        s12 = est_switch(prof1[k1], k1, k2, line_bytes, tag_bytes) if k1 != k2 else 0
        s21 = est_switch(prof2[k2], k2, k1, line_bytes, tag_bytes) if k1 != k2 else 0
        table.append((T1[k1] + T2[k2] + s12 + s21, k1 + k2, k1, k2, T1[k1], T2[k2], s12, s21))
    table.sort()
    return table


def run_ours_v2(warm, trace, n_iter, mode="sw", order=SIZES, adapt_every=0, profile_iters=1,
                switch_margin=0.0, profile_max=8, skip_warmup=1, shadow_warm=1, info=None):
    """Improved adaptive policy. Two variants, both with a switch-cost threshold.

    mode="sw"  (same-window): every candidate size is evaluated on the SAME profiling
        iterations, each from the same cache-state snapshot, as shadow runs that do not
        disturb the real execution. The real cache keeps running the incumbent pair
        during profiling. Candidates therefore see identical traffic, and the decision
        cannot depend on trial order. The shadow runs are an idealised, zero-cost
        counterfactual (a full-cache analogue of set dueling); this is an upper bound
        on what profiling-based selection can achieve.

    mode="norm" (sequential, normalised): realistic exploration like the original
        policy - candidate j really runs on iteration phase_start+j - but each
        candidate's traffic is divided by that iteration's access count before scoring,
        so a candidate is not rewarded for drawing a light iteration (e.g. a tiny BFS
        level). Profiling traffic is real and counted.

    mode="pair" (same-window, pair-aware): like "sw", but all len(order)**2 (k1,k2) pairs
        are evaluated directly on the shadow runs, each kernel at its own size, so the
        score includes how one kernel's CTC size changes the cache state the other kernel
        sees, plus the real kernel-boundary switch traffic. Before the first decision the
        real cache first runs `skip_warmup` iterations with the incumbent, because
        iteration 0 replays the trace used to warm the caches and is not representative.
        Each candidate's shadow copy then runs `shadow_warm` unscored iterations before its
        scored window, so the score reflects the pair's own steady state, including the cost
        K2's allocation imposes on the next iteration's K1.

    Switch-cost threshold (all modes): at a phase boundary the policy keeps the
    incumbent pair unless the estimated saving over the rest of the phase exceeds the
    one-time cost of switching to the new pair, plus switch_margin x incumbent cost.
    """
    P = warm.params
    line_bytes = P[PARAM_NAMES.index("line")]
    tag_bytes = P[PARAM_NAMES.index("tag_bytes")]
    sizes = tuple(order)

    s = warm.clone()
    start = s.stats()
    out = np.zeros((n_iter, 2, NS), dtype=np.int64)
    ks = np.zeros((n_iter, 2), dtype=np.int64)
    if adapt_every <= 0:
        adapt_every = n_iter

    k0 = int(P[PARAM_NAMES.index("init_k")])
    incumbent = (k0, k0)               # the warm-up setting until the first decision
    picks, tables, decisions, windows = [], [], [], []

    def run_iter(it, k1, k2):
        kerns = trace.at(it)
        out[it, 0] = run_kernel(s, k1, kerns[0])
        out[it, 1] = run_kernel(s, k2, kerns[1])
        ks[it] = (k1, k2)

    for phase_start in range(0, n_iter, adapt_every):
        phase_end = min(n_iter, phase_start + adapt_every)
        phase_base = s.clone()
        T1, T2, prof1, prof2 = {}, {}, {}, {}

        if mode == "sw":
            # Evaluate every candidate on the same iterations. Start with profile_iters
            # iterations and extend one iteration at a time, up to profile_max, until the
            # window is informative: candidates' costs differ AND the window issued at
            # least as many accesses as the L2 has lines (so eviction behaviour is
            # exercised; small BFS levels are not). The real cache runs the incumbent meanwhile.
            limit = min(profile_max, phase_end - phase_start)
            # a window smaller than the L2 itself cannot show how a size behaves under eviction
            min_accesses = int(P[PARAM_NAMES.index("l2_sets")] * P[PARAM_NAMES.index("l2_ways")])
            n_prof = min(profile_iters, limit)
            shadows = {kk: phase_base.clone() for kk in sizes}
            tot1 = {kk: 0 for kk in sizes}
            tot2 = {kk: 0 for kk in sizes}
            done = 0
            while True:
                for it in range(phase_start + done, phase_start + n_prof):
                    kerns = trace.at(it)
                    for kk in sizes:
                        t = shadows[kk]
                        tot1[kk] += dram_noswitch(run_kernel(t, kk, kerns[0]))
                        prof1[kk] = t.dirty_profile()
                        tot2[kk] += dram_noswitch(run_kernel(t, kk, kerns[1]))
                        prof2[kk] = t.dirty_profile()
                done = n_prof
                costs = {tot1[kk] + tot2[kk] for kk in sizes}
                seen = sum(len(trace.at(i)[0][0]) + len(trace.at(i)[1][0])
                           for i in range(phase_start, phase_start + n_prof))
                informative = len(costs) > 1 and seen >= min_accesses
                if informative or n_prof >= limit:
                    break
                n_prof += 1
            for kk in sizes:
                T1[kk], T2[kk] = tot1[kk] / n_prof, tot2[kk] / n_prof
            for it in range(phase_start, phase_start + n_prof):   # real execution: incumbent
                run_iter(it, *incumbent)
            next_it = phase_start + n_prof
        elif mode == "pair":
            skip = min(skip_warmup, phase_end - phase_start - 1) if phase_start == 0 else 0
            for it in range(phase_start, phase_start + skip):       # warm-up replay: incumbent
                run_iter(it, *incumbent)
            w0 = phase_start + skip
            phase_base = s.clone()
            min_accesses = int(P[PARAM_NAMES.index("l2_sets")] * P[PARAM_NAMES.index("l2_ways")])
            pairs_ = [(k1, k2) for k1 in sizes for k2 in sizes]
            shadows = {pq: phase_base.clone() for pq in pairs_}
            tot = {pq: 0 for pq in pairs_}
            # Shadow warm-up: every candidate pair first runs `shadow_warm` unscored iterations in
            # its own copy, so the scored iterations see the pair's own steady state, including
            # what K2's allocation does to the next iteration's K1. The one-time transition from
            # the incumbent also falls in the unscored part.
            warm = min(shadow_warm, max(0, phase_end - w0 - 1))
            for it in range(w0, w0 + warm):
                kerns = trace.at(it)
                for (k1, k2) in pairs_:
                    run_kernel(shadows[(k1, k2)], k1, kerns[0])
                    run_kernel(shadows[(k1, k2)], k2, kerns[1])
            s0 = w0 + warm                                         # first scored iteration
            limit = min(profile_max, phase_end - s0)
            n_prof, done = min(profile_iters, limit), 0
            while True:
                for it in range(s0 + done, s0 + n_prof):
                    kerns = trace.at(it)
                    for (k1, k2) in pairs_:
                        t = shadows[(k1, k2)]
                        d1 = run_kernel(t, k1, kerns[0])
                        d2 = run_kernel(t, k2, kerns[1])
                        sw1 = int(d1[IX["switch_data"]] + d1[IX["switch_tag"]])
                        sw2 = int(d2[IX["switch_data"]] + d2[IX["switch_tag"]])
                        # without a shadow warm-up the very first switch (incumbent -> k1) is the
                        # one-time transition, handled by the threshold below; later switches are
                        # steady cost
                        first = (it == s0 and warm == 0)
                        tot[(k1, k2)] += dram_noswitch(d1) + dram_noswitch(d2) + sw2 + (0 if first else sw1)
                done = n_prof
                seen = sum(len(trace.at(i)[0][0]) + len(trace.at(i)[1][0]) for i in range(s0, s0 + n_prof))
                if (len(set(tot.values())) > 1 and seen >= min_accesses) or n_prof >= limit:
                    break
                n_prof += 1
            for it in range(w0, s0 + n_prof):                       # real execution: incumbent
                run_iter(it, *incumbent)
            next_it = s0 + n_prof
            # table rows: (score, k1+k2, k1, k2, ...) as in _score_table
            table = sorted((tot[(k1, k2)] / n_prof, k1 + k2, k1, k2, 0, 0, 0, 0) for (k1, k2) in pairs_)
            best = (table[0][2], table[0][3])
            chosen, reason = best, "best"
            if best != incumbent and incumbent in tot:
                inc_cost = tot[incumbent] / n_prof
                remaining = max(1, phase_end - next_it)
                saving = (inc_cost - table[0][0]) * remaining
                transition = est_switch(s.dirty_profile(), s.k, best[0], line_bytes, tag_bytes)
                if saving <= transition + switch_margin * inc_cost * remaining:
                    chosen, reason = incumbent, "kept: saving %.0f B <= switch %.0f B + margin" % (saving, transition)
            incumbent = chosen
            windows.append((w0, next_it))
            picks.append(chosen)
            tables.append(table)
            decisions.append(reason)
            for it in range(next_it, phase_end):
                run_iter(it, *chosen)
            continue
        elif mode == "norm":
            n_prof = min(len(sizes), phase_end - phase_start)
            for j, kk in enumerate(sizes[:n_prof]):
                it = phase_start + j
                kerns = trace.at(it)
                t = phase_base.clone()
                d1 = run_kernel(t, kk, kerns[0]); prof1[kk] = t.dirty_profile()
                d2 = run_kernel(t, kk, kerns[1]); prof2[kk] = t.dirty_profile()
                n1, n2 = max(1, len(kerns[0][0])), max(1, len(kerns[1][0]))
                T1[kk] = dram_noswitch(d1) / n1            # bytes per access
                T2[kk] = dram_noswitch(d2) / n2
                run_iter(it, kk, kk)                       # real exploration, real cost
            # scale back to bytes per iteration using the first profiling iteration's size
            ref = trace.at(phase_start)
            n1r, n2r = max(1, len(ref[0][0])), max(1, len(ref[1][0]))
            for kk in T1:
                T1[kk] *= n1r
                T2[kk] *= n2r
            next_it = phase_start + n_prof
        else:
            raise ValueError("unknown mode %r" % mode)

        if not T1:
            break
        avail = tuple(T1)
        table = _score_table(T1, T2, prof1, prof2, avail, line_bytes, tag_bytes)
        best = (table[0][2], table[0][3])

        # switch-cost threshold against the incumbent
        chosen, reason = best, "best"
        if best != incumbent and incumbent[0] in avail and incumbent[1] in avail:
            inc_cost = [r[0] for r in table if (r[2], r[3]) == incumbent][0]
            remaining = max(1, phase_end - next_it)
            saving = (inc_cost - table[0][0]) * remaining
            prof_now = s.dirty_profile()
            k_now = s.k
            transition = est_switch(prof_now, k_now, best[0], line_bytes, tag_bytes)
            if saving <= transition + switch_margin * inc_cost * remaining:
                chosen, reason = incumbent, "kept: saving %.0f B <= switch %.0f B + margin" % (saving, transition)
        incumbent = chosen
        windows.append((phase_start, next_it))
        picks.append(chosen)
        tables.append(table)
        decisions.append(reason)

        for it in range(next_it, phase_end):
            run_iter(it, *chosen)

    check_conservation(s, start, out, "ours-%s order=%s" % (mode, sizes))
    if info is not None:
        info["end_flush"] = end_flush_delta(s)
        info["decisions"] = decisions
        info["windows"] = windows
    return out, ks, picks, tables


def _task(t):
    params, path, do_dedupe, kind, n_iter, a, b, adapt_every = t
    trace = Trace.load(path, do_dedupe)
    warm = make_warm(params, trace)
    info = {}
    if kind == "pair":
        return kind, (a, b), run_pair(warm, trace, a, b, n_iter, info=info), info["end_flush"]
    order = tuple(a)
    if kind == "ours2":
        mode, profile_iters, margin, profile_max, skip_warmup, shadow_warm = b
        out, ks, picks, tables = run_ours_v2(warm, trace, n_iter, mode=mode, order=order,
                                             adapt_every=adapt_every, profile_iters=profile_iters,
                                             switch_margin=margin, profile_max=profile_max,
                                             skip_warmup=skip_warmup, shadow_warm=shadow_warm, info=info)
        return kind, (mode, order), (out, ks, picks, tables, info["decisions"]), info["end_flush"]
    out, ks, picks, tables = run_ours(warm, trace, n_iter, order=order, adapt_every=adapt_every, info=info)
    return kind, order, (out, ks, picks, tables), info["end_flush"]

# ----------------------------------------------------------------------------- reporting
def window(arr, start, line=None):
    """Sum a (iters,2,NS) array over iterations >= start -> (NS,) vector."""
    return arr[start:].sum(axis=(0, 1))


def metrics(v, bw_gbps):
    g = lambda n: int(v[IX[n]])
    data = g("dram_data_rd") + g("dram_data_wr")
    tp, tu = g("tag_probe"), g("tag_update")
    sw = g("switch_data") + g("switch_tag")
    dram = data + tp + tu + sw
    scm = g("scm_rd") + g("scm_wr") + g("switch_scm_wr")
    lk = g("ctc_hit") + g("ctc_miss")
    return {"dram_B": dram, "data_B": data, "tag_probe_B": tp, "tag_update_B": tu, "switch_B": sw,
            "scm_B": scm, "ctc_hit_rate": (g("ctc_hit") / lk) if lk else 0.0,
            "proxy_ms": (dram + scm) / (bw_gbps * 1e9) * 1e3}


MB = 1 << 20

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trace", required=True, help=".npz with four trace arrays; object arrays enable per-iteration traffic")
    ap.add_argument("--iters", type=int, default=50)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out", default="results")
    ap.add_argument("--l2-mb", type=float, default=4.0)
    ap.add_argument("--l2-ways", type=int, default=DEFAULT_L2_WAYS)
    ap.add_argument("--dc-ratio", type=float, default=0.375)
    ap.add_argument("--tag-bytes", type=int, default=32)
    ap.add_argument("--write-fetch", action="store_true", help="L2 write miss fetches the line")
    ap.add_argument("--no-dirty-in-tag", action="store_true")
    ap.add_argument("--no-dedupe", action="store_true")
    ap.add_argument("--bw-gbps", type=float, default=320.0, help="bandwidth for the time proxy")
    ap.add_argument("--reverse-check", action="store_true", help="also run trials in reverse order")
    ap.add_argument("--select-window", choices=("steady", "all"), default="steady",
                    help="window used to pick Best fixed and the oracle (default: steady, the window "
                         "the comparison is reported on; falls back to all when there is no steady window)")
    ap.add_argument("--no-flush-control", action="store_true",
                    help="skip the flush-only control run for the oracle pair")
    ap.add_argument("--policies", default="orig,sw,pair",
                    help="adaptive variants to run: orig (original Ours), sw (same-window, per size), "
                         "pair (same-window, all (k1,k2) pairs, warm-up skipped), norm (sequential, "
                         "per-access normalised); comma separated")
    ap.add_argument("--shadow-warm", type=int, default=1,
                    help="pair variant: unscored iterations each candidate's shadow copy runs before its "
                         "scored window")
    ap.add_argument("--skip-warmup", type=int, default=1,
                    help="pair variant: iterations run with the incumbent before the first profiling "
                         "window (iteration 0 replays the warm-up trace)")
    ap.add_argument("--profile-iters", type=int, default=1,
                    help="same-window variant: iterations each candidate is evaluated on")
    ap.add_argument("--profile-max", type=int, default=8,
                    help="same-window variant: longest profiling window while it is not yet informative")
    ap.add_argument("--switch-margin", type=float, default=0.0,
                    help="improved variants: extra saving required to switch, as a fraction of the "
                         "incumbent's cost (hysteresis); the switch-cost threshold always applies")
    ap.add_argument("--final-flush", action="store_true",
                    help="charge an end-of-run flush of dirty L2 lines and CTC tags to the last iteration "
                         "(its size is always reported either way)")
    ap.add_argument("--adapt-every", type=int, default=0,
                    help="re-profile Ours every N iterations; 0 keeps the original one-time selection")
    a = ap.parse_args()
    if a.l2_ways <= max(SIZES):
        ap.error(
            f"--l2-ways must be greater than the largest CTC allocation ({max(SIZES)})"
        )

    os.makedirs(a.out, exist_ok=True)
    trace = Trace.load(a.trace, not a.no_dedupe)
    fp = trace.footprint_bytes()
    params = build_params(fp, l2_bytes=int(a.l2_mb * MB), l2_ways=a.l2_ways,
                          tag_bytes=a.tag_bytes, dc_ratio=a.dc_ratio,
                          write_fetch=int(a.write_fetch), dirty_in_tag=0 if a.no_dirty_in_tag else 1)
    P = dict(zip(PARAM_NAMES, params))
    print("footprint %.1f MiB | L2 %d sets x %d ways | DRAM-cache lines %d (%.1f MiB) | DRAM rows %d | CTC sets/way %d"
          % (fp / MB, P["l2_sets"], P["l2_ways"], P["num_dc"],
             P["num_dc"] * P["dc_line"] / MB,
             P["num_dc"] // P["row_lines"], P["ctc_sets"]))
    print("trace: %s (%d iteration traces)" % ("dynamic" if trace.dynamic else "static", trace.iterations))
    print("accesses/iter: K1 %d, K2 %d" % (len(trace.at(0)[0][0]), len(trace.at(0)[1][0])))
    trace_dynamic = trace.dynamic
    # Free the parent's copy before the runs start: every task loads its own copy,
    # and a large trace (PageRank, about 7 GB loaded) would otherwise be held twice.
    del trace
    import gc
    gc.collect()

    _lib()        # build/load the core once here, before any worker processes start
    tasks = [(params, a.trace, not a.no_dedupe, "pair", a.iters, k1, k2, a.adapt_every)
             for k1 in SIZES for k2 in SIZES]
    tasks.append((params, a.trace, not a.no_dedupe, "ours", a.iters, list(SIZES), 0, a.adapt_every))
    if a.reverse_check:
        tasks.append((params, a.trace, not a.no_dedupe, "ours", a.iters, list(SIZES)[::-1], 0, a.adapt_every))
    policies = [x.strip() for x in a.policies.split(",") if x.strip()]
    for mode in ("sw", "pair", "norm"):
        if mode in policies:
            for order in ([list(SIZES), list(SIZES)[::-1]] if a.reverse_check else [list(SIZES)]):
                tasks.append((params, a.trace, not a.no_dedupe, "ours2", a.iters, order,
                              (mode, a.profile_iters, a.switch_margin, a.profile_max, a.skip_warmup,
                               a.shadow_warm),
                              a.adapt_every))
    if a.jobs > 1:
        with ProcessPoolExecutor(max_workers=a.jobs) as ex:
            results = list(ex.map(_task, tasks))
    else:
        results = [_task(t) for t in tasks]

    flush = {}
    for kind, key, r, fl in results:
        flush[(kind, key)] = fl
        if a.final_flush:
            arr = r if kind == "pair" else r[0]
            arr[-1, 1] += fl      # last kernel of the last iteration: in both windows
    pairs = {key: arr for kind, key, arr, _ in results if kind == "pair"}
    ours = [(key, r) for kind, key, r, _ in results if kind == "ours"]
    ours2 = {key: r for kind, key, r, _ in results if kind == "ours2"}
    trial = len(SIZES)

    def row(name, arr, ks_desc, fl=None):
        r = {"policy": name, "k1_k2": ks_desc}
        for wname, st in (("all", 0), ("steady", trial)):
            m = metrics(window(arr, st), a.bw_gbps)
            for kk, vv in m.items():
                r["%s_%s" % (wname, kk)] = vv
        fm = metrics(fl, a.bw_gbps)
        r["end_flush_dram_B"] = fm["dram_B"]
        r["end_flush_scm_B"] = fm["scm_B"]
        r["end_flush_included"] = int(a.final_flush)
        return r

    rows = []
    for s in SIZES:
        rows.append(row("Fixed-%d" % s, pairs[(s, s)], "%d,%d" % (s, s), flush[("pair", (s, s))]))
    sel_start = trial if (a.select_window == "steady" and a.iters > trial) else 0
    sel_name = "steady" if sel_start else "all"
    best_fixed_k = min(SIZES, key=lambda s: metrics(window(pairs[(s, s)], sel_start), a.bw_gbps)["dram_B"])
    rows.append(row("Best fixed", pairs[(best_fixed_k, best_fixed_k)], "%d,%d" % (best_fixed_k, best_fixed_k),
                    flush[("pair", (best_fixed_k, best_fixed_k))]))
    orc = min(pairs, key=lambda p: metrics(window(pairs[p], sel_start), a.bw_gbps)["dram_B"])
    rows.append(row("Per-kernel oracle", pairs[orc], "%d,%d" % orc, flush[("pair", orc)]))
    if orc[0] != orc[1] and not a.no_flush_control:
        trace_c = Trace.load(a.trace, not a.no_dedupe)
        info_c = {}
        carr = run_flush_control(make_warm(params, trace_c), trace_c, orc[0], orc[1], a.iters, info=info_c)
        if a.final_flush:
            carr[-1, 1] += info_c["end_flush"]
        rows.append(row("Flush-only control", carr, "%d*" % min(orc), info_c["end_flush"]))
    (order, (oarr, oks, opicks, otables)) = ours[0]
    pick_desc = ";".join("%d,%d" % p for p in opicks)
    rows.append(row("Ours", oarr, pick_desc, flush[("ours", order)]))
    if a.reverse_check:
        (rorder, (rarr, rks, rpicks, rtables)) = ours[1]
        rpick_desc = ";".join("%d,%d" % p for p in rpicks)
        rows.append(row("Ours (reverse trials)", rarr, rpick_desc, flush[("ours", rorder)]))
    LABEL = {"sw": "Ours-SW", "pair": "Ours-SWP", "norm": "Ours-norm"}
    v2_picks = {}
    for (mode, order2), r2 in ours2.items():
        rev = tuple(order2) != tuple(SIZES)
        name = LABEL[mode] + (" (reverse)" if rev else "")
        v2_picks[name] = (r2[2], r2[4])
        rows.append(row(name, r2[0], ";".join("%d,%d" % p for p in r2[2]), flush[("ours2", (mode, order2))]))

    bf_all = [r for r in rows if r["policy"] == "Best fixed"][0]
    for r in rows:
        for w in ("all", "steady"):
            denom = bf_all["%s_dram_B" % w]
            r["%s_vs_best_fixed_pct" % w] = (
                "N/A" if denom == 0 else
                100.0 * (r["%s_dram_B" % w] - denom) / denom
            )

    # ---- print ----
    steady_title = (
        "STEADY STATE: no post-trial iterations"
        if a.iters <= trial
        else "STEADY STATE: iterations %d-%d (initial trials excluded)" %
             (trial + 1, a.iters)
    )

    for w, title in (
        ("all", "ALL %d iterations (ours includes the 4 trial iterations)" % a.iters),
        ("steady", steady_title),
    ):
        print("\n== %s ==" % title)
        print("%-22s %-5s %9s %9s %9s %9s %9s %9s %8s %8s" %
              ("policy", "k1,k2", "DRAM MB", "data", "tagProbe",
               "tagUpd", "switch", "SCM MB", "vsBestFx", "time ms"))

        for r in rows:
            pct = r[w + "_vs_best_fixed_pct"]
            pct_text = "N/A" if pct == "N/A" else "%+.2f%%" % pct

            print("%-22s %-5s %9.2f %9.2f %9.2f %9.2f %9.2f %9.2f %8s %8.3f" %
                  (r["policy"],
                   r["k1_k2"],
                   r[w + "_dram_B"] / MB,
                   r[w + "_data_B"] / MB,
                   r[w + "_tag_probe_B"] / MB,
                   r[w + "_tag_update_B"] / MB,
                   r[w + "_switch_B"] / MB,
                   r[w + "_scm_B"] / MB,
                   pct_text,
                   r[w + "_proxy_ms"]))
    print("\n== END-OF-RUN FLUSH (dirty L2 lines + dirty CTC tags still resident after the last iteration) ==")
    print("%s" % ("INCLUDED in the totals above (--final-flush)" if a.final_flush else
                  "NOT included in the totals above; use --final-flush to charge it"))
    print("%-22s %9s %9s %10s" % ("policy", "DRAM MB", "SCM MB", "% of all"))
    for r in rows:
        tot = r["all_dram_B"] if a.final_flush else r["all_dram_B"] + r["end_flush_dram_B"]
        print("%-22s %9.2f %9.2f %9s" % (r["policy"], r["end_flush_dram_B"] / MB, r["end_flush_scm_B"] / MB,
                                         "N/A" if tot == 0 else "%.3f%%" % (100.0 * r["end_flush_dram_B"] / tot)))
    print("Accounting checks: PASSED on every kernel run, every policy (counter identities + conservation)")
    print("\nOurs selected phase pairs (K1,K2) = %s" % (opicks,))
    print("Score table for final phase (best 5): total, k1, k2, T1, T2, S12, S21")
    for t in otables[-1][:5]:
        print("  %d  k1=%d k2=%d  T1=%d T2=%d S12=%d S21=%d" % (t[0], t[2], t[3], t[4], t[5], t[6], t[7]))
    print("Oracle picked (K1,K2) = %s; Best fixed and oracle selected on the %s window" % (orc, sel_name))
    if any(r["policy"] == "Flush-only control" for r in rows):
        print("Flush-only control: both kernels at k=%d, with the oracle pair's data-way flushes but no extra"
              " tag-cache ways" % min(orc))
    if a.reverse_check:
        print("Reverse-order phase picks = %s -> %s" % (rpicks, "SAME as forward" if rpicks == opicks else "DIFFERENT (trial order bias!)"))
    for mode in ("sw", "pair", "norm"):
        f, r_ = v2_picks.get(LABEL[mode]), v2_picks.get(LABEL[mode] + " (reverse)")
        if f:
            print("%s picks = %s%s" % (LABEL[mode], f[0], "" if not r_ else
                  "; reverse = %s -> %s" % (r_[0], "SAME" if r_[0] == f[0] else "DIFFERENT")))
            kept = [d for d in f[1] if d.startswith("kept")]
            if kept:
                print("  switch-cost threshold kept the incumbent in %d of %d phases" % (len(kept), len(f[1])))
    print("\nPer-kernel DRAM traffic by fixed CTC size, steady state (MB):")
    print("  size   K1 MB    K2 MB")
    for s in SIZES:
        arr = pairs[(s, s)][trial:]
        print("  %d  %9.2f %9.2f" % (s, dram_noswitch(arr[:, 0].sum(axis=0)) / MB,
                                     dram_noswitch(arr[:, 1].sum(axis=0)) / MB))

    # ---- save ----
    with open(os.path.join(a.out, "summary.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
    with open(os.path.join(a.out, "ours_iterations.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["iter", "k1", "k2", "dram_MB_K1", "dram_MB_K2", "switch_MB", "tag_probe_MB"])
        for it in range(a.iters):
            d1, d2 = oarr[it, 0], oarr[it, 1]
            sw = d1[IX["switch_data"]] + d1[IX["switch_tag"]] + d2[IX["switch_data"]] + d2[IX["switch_tag"]]
            wr.writerow([it + 1, oks[it][0], oks[it][1], dram_noswitch(d1) / MB, dram_noswitch(d2) / MB,
                         sw / MB, (d1[IX["tag_probe"]] + d2[IX["tag_probe"]]) / MB])
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump({"params": P, "footprint_B": fp, "trace_dynamic": trace_dynamic,
                   "adapt_every": a.adapt_every, "final_flush": a.final_flush,
                   "accounting_checks": "passed", "ours_picks": opicks,
                   "improved_picks": {k: {"picks": v[0], "decisions": v[1]} for k, v in v2_picks.items()},
                   "profile_iters": a.profile_iters, "profile_max": a.profile_max,
                   "skip_warmup": a.skip_warmup, "shadow_warm": a.shadow_warm,
                   "switch_margin": a.switch_margin, "policies": a.policies, "oracle_pick": orc,
                   "best_fixed": best_fixed_k, "select_window": sel_name, "rows": rows}, f, indent=1)
    try:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
        for axx, w in zip(ax, ("all", "steady")):
            names = [r["policy"] for r in rows]; x = np.arange(len(rows)); bot = np.zeros(len(rows))
            for key, lab in (("data_B", "data"), ("tag_probe_B", "tag probes"), ("tag_update_B", "tag updates"),
                             ("switch_B", "switch write-backs")):
                v = np.array([r["%s_%s" % (w, key)] for r in rows]) / MB
                axx.bar(x, v, bottom=bot, label=lab); bot += v
            axx.set_xticks(x); axx.set_xticklabels(names, rotation=30, ha="right")
            axx.set_ylabel("DRAM traffic (MB)"); axx.set_title("all iterations" if w == "all" else "steady state (trials excluded)")
        ax[0].legend(); fig.tight_layout(); fig.savefig(os.path.join(a.out, "traffic.png"), dpi=130)
    except Exception as e:
        print("(plot skipped: %s)" % e)
    print("\nSaved summary.csv, summary.json, ours_iterations.csv, traffic.png in %s/" % a.out)


if __name__ == "__main__":
    main()
