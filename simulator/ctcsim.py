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

def _lib():
    global _LIB
    if _LIB is not None:
        return _LIB
    so = os.path.join(HERE, "libctc.so")
    src = os.path.join(HERE, "ctc_core.cpp")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        cxx = "/usr/bin/g++" if os.path.exists("/usr/bin/g++") else (shutil.which("g++") or "g++")
        subprocess.check_call([cxx, "-O2", "-std=c++11", "-shared", "-fPIC", "-o", so, src])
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
        z = np.load(path, allow_pickle=True)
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
def run_kernel(sim, k, kern):
    """Switch to CTC size k (cost goes to the switch counters), replay one kernel, return stats delta."""
    before = sim.stats()
    sim.set_k(k)
    sim.run(*kern)
    return sim.stats() - before


def dram_noswitch(d):
    return int(d[IX["dram_data_rd"]] + d[IX["dram_data_wr"]] + d[IX["tag_probe"]] + d[IX["tag_update"]])


def make_warm(params, trace):
    """One iteration with 4 CTC ways (the paper's setting) fills the caches. Excluded from results."""
    s = Sim(params)
    s.set_k(params[PARAM_NAMES.index("init_k")])
    for kern in trace.at(0):
        s.run(*kern)
    return s


def run_pair(warm, trace, k1, k2, n_iter):
    s = warm.clone()
    out = np.zeros((n_iter, 2, NS), dtype=np.int64)
    for it in range(n_iter):
        kerns = trace.at(it)
        out[it, 0] = run_kernel(s, k1, kerns[0])
        out[it, 1] = run_kernel(s, k2, kerns[1])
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


def run_ours(warm, trace, n_iter, order=SIZES, sizes=SIZES, adapt_every=0):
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

    return out, ks, picks, tables


def _task(t):
    params, path, do_dedupe, kind, n_iter, a, b, adapt_every = t
    trace = Trace.load(path, do_dedupe)
    warm = make_warm(params, trace)
    if kind == "pair":
        return kind, (a, b), run_pair(warm, trace, a, b, n_iter)
    order = tuple(a)
    out, ks, picks, tables = run_ours(warm, trace, n_iter, order=order, adapt_every=adapt_every)
    return kind, order, (out, ks, picks, tables)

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

    tasks = [(params, a.trace, not a.no_dedupe, "pair", a.iters, k1, k2, a.adapt_every)
             for k1 in SIZES for k2 in SIZES]
    tasks.append((params, a.trace, not a.no_dedupe, "ours", a.iters, list(SIZES), 0, a.adapt_every))
    if a.reverse_check:
        tasks.append((params, a.trace, not a.no_dedupe, "ours", a.iters, list(SIZES)[::-1], 0, a.adapt_every))
    if a.jobs > 1:
        with ProcessPoolExecutor(max_workers=a.jobs) as ex:
            results = list(ex.map(_task, tasks))
    else:
        results = [_task(t) for t in tasks]

    pairs = {key: arr for kind, key, arr in results if kind == "pair"}
    ours = [(key, r) for kind, key, r in results if kind == "ours"]
    trial = len(SIZES)

    def row(name, arr, ks_desc, picks=None):
        r = {"policy": name, "k1_k2": ks_desc}
        for wname, st in (("all", 0), ("steady", trial)):
            m = metrics(window(arr, st), a.bw_gbps)
            for kk, vv in m.items():
                r["%s_%s" % (wname, kk)] = vv
        return r

    rows = []
    for s in SIZES:
        rows.append(row("Fixed-%d" % s, pairs[(s, s)], "%d,%d" % (s, s)))
    best_fixed_k = min(SIZES, key=lambda s: metrics(window(pairs[(s, s)], 0), a.bw_gbps)["dram_B"])
    rows.append(row("Best fixed", pairs[(best_fixed_k, best_fixed_k)], "%d,%d" % (best_fixed_k, best_fixed_k)))
    orc = min(pairs, key=lambda p: metrics(window(pairs[p], 0), a.bw_gbps)["dram_B"])
    rows.append(row("Per-kernel oracle", pairs[orc], "%d,%d" % orc))
    (order, (oarr, oks, opicks, otables)) = ours[0]
    pick_desc = ";".join("%d,%d" % p for p in opicks)
    rows.append(row("Ours", oarr, pick_desc))
    if a.reverse_check:
        (rorder, (rarr, rks, rpicks, rtables)) = ours[1]
        rpick_desc = ";".join("%d,%d" % p for p in rpicks)
        rows.append(row("Ours (reverse trials)", rarr, rpick_desc))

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
    print("\nOurs selected phase pairs (K1,K2) = %s" % (opicks,))
    print("Score table for final phase (best 5): total, k1, k2, T1, T2, S12, S21")
    for t in otables[-1][:5]:
        print("  %d  k1=%d k2=%d  T1=%d T2=%d S12=%d S21=%d" % (t[0], t[2], t[3], t[4], t[5], t[6], t[7]))
    print("Oracle picked (K1,K2) = %s" % (orc,))
    if a.reverse_check:
        print("Reverse-order phase picks = %s -> %s" % (rpicks, "SAME as forward" if rpicks == opicks else "DIFFERENT (trial order bias!)"))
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
        json.dump({"params": P, "footprint_B": fp, "trace_dynamic": trace.dynamic,
                   "adapt_every": a.adapt_every, "ours_picks": opicks, "oracle_pick": orc,
                   "best_fixed": best_fixed_k, "rows": rows}, f, indent=1)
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
