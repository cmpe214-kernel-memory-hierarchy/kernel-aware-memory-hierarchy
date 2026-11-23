// ctc_core.cpp
// Functional traffic model: configurable GPU L2 + Configurable Tag Cache (CTC)
// + DRAM-cache tags + SCM (bytes only). No timing. Plain C++11.
//
// Build:  /usr/bin/g++ -O2 -std=c++11 -shared -fPIC -o libctc.so ctc_core.cpp
//
// Way ownership (k = number of L2 ways given to the CTC, 0..15):
//   data ways : 0 .. 15-k      (physical way index)
//   CTC ways  : 0 .. k-1       (CTC way i lives in physical way 15-i)
// Changing k flushes the ways that change owner:
//   data -> CTC : dirty data lines written back (line bytes each), clean dropped
//   CTC -> data : dirty tag entries written back (tag bytes each), clean dropped
#include <cstddef>
#include <cstdint>
#include <vector>

using std::size_t;

typedef uint64_t u64;
typedef uint32_t u32;
typedef uint8_t u8;

enum Stat {
  S_L2_RD_HIT, S_L2_RD_MISS, S_L2_WR_HIT, S_L2_WR_MISS,
  S_CTC_HIT, S_CTC_MISS,
  S_DC_HIT, S_DC_MISS, S_WB_DC_HIT, S_WB_DC_MISS,
  S_DRAM_DATA_RD, S_DRAM_DATA_WR, S_TAG_PROBE, S_TAG_UPDATE,
  S_SWITCH_DATA, S_SWITCH_TAG, S_SWITCH_DIRTY_LINES, S_SWITCH_DIRTY_TAGS,
  S_SCM_RD, S_SCM_WR, S_SWITCH_SCM_WR, S_ACCESSES,
  S_N
};

enum Param {
  P_L2_SETS, P_L2_WAYS, P_LINE, P_DC_LINE, P_NUM_DC, P_ROW_LINES, P_CTC_SETS,
  P_TAG_BYTES, P_INIT_K, P_WRITE_FETCH, P_DIRTY_IN_TAG,
  P_N
};

class Sim {
 public:
  explicit Sim(const long long* p) {
    for (int i = 0; i < P_N; i++) P[i] = p[i];
    sets = (u64)P[P_L2_SETS];
    ways = (int)P[P_L2_WAYS];
    line_bytes = (u64)P[P_LINE];
    shift = 0;
    while ((1ULL << shift) < line_bytes) shift++;
    dc_bytes = (u64)P[P_DC_LINE];
    lpd = dc_bytes / line_bytes;           // L2 lines per DRAM-cache line
    num_dc = (u64)P[P_NUM_DC];
    row_lines = (u64)P[P_ROW_LINES];
    ctc_sets = (u64)P[P_CTC_SETS];
    tag_bytes = (u64)P[P_TAG_BYTES];
    write_fetch = P[P_WRITE_FETCH] != 0;
    dirty_in_tag = P[P_DIRTY_IN_TAG] != 0;
    k = (int)P[P_INIT_K];
    clk = 0;
    for (int i = 0; i < S_N; i++) st[i] = 0;
    l2_tag.assign(sets * ways, 0); l2_lru.assign(sets * ways, 0);
    l2_val.assign(sets * ways, 0); l2_dirty.assign(sets * ways, 0);
    c_tag.assign(ctc_sets * ways, 0); c_lru.assign(ctc_sets * ways, 0);
    c_val.assign(ctc_sets * ways, 0); c_dirty.assign(ctc_sets * ways, 0);
    dc_tag.assign(num_dc, 0); dc_val.assign(num_dc, 0); dc_dirty.assign(num_dc, 0);
  }

  // ---- L2 access (line address, not byte address) ----
  void access(u64 line, int wr) {
    st[S_ACCESSES]++;
    size_t base = (size_t)((line % sets) * ways);
    int dw = ways - k;
    for (int w = 0; w < dw; w++) {
      if (l2_val[base + w] && l2_tag[base + w] == line) {
        l2_lru[base + w] = ++clk;
        if (wr) l2_dirty[base + w] = 1;
        st[wr ? S_L2_WR_HIT : S_L2_RD_HIT]++;
        return;
      }
    }
    st[wr ? S_L2_WR_MISS : S_L2_RD_MISS]++;
    if (!wr || write_fetch) mem_read(line);
    int v = victim(&l2_val[base], &l2_lru[base], dw);
    if (l2_val[base + v] && l2_dirty[base + v]) mem_writeback(l2_tag[base + v]);
    l2_tag[base + v] = line;
    l2_val[base + v] = 1;
    l2_dirty[base + v] = (u8)(wr ? 1 : 0);
    l2_lru[base + v] = ++clk;
  }

  void run(const u64* addr, const u8* wr, u64 n) {
    for (u64 i = 0; i < n; i++) access(addr[i] >> shift, wr[i] ? 1 : 0);
  }

  // ---- change the CTC size; flush ways that change owner ----
  void set_k(int nk) {
    if (nk == k) return;
    if (nk > k) {                              // data ways [16-nk, 16-k) leave data
      int lo = ways - nk, hi = ways - k;
      for (u64 s = 0; s < sets; s++)
        for (int w = lo; w < hi; w++) {
          size_t i = (size_t)(s * ways + w);
          if (!l2_val[i]) continue;
          if (l2_dirty[i]) {
            st[S_SWITCH_DATA] += line_bytes;
            st[S_SWITCH_DIRTY_LINES]++;
            flush_line_to_dc(l2_tag[i]);
          }
          l2_val[i] = 0; l2_dirty[i] = 0;
        }
    } else {                                   // CTC ways [nk, k) leave the CTC
      for (u64 s = 0; s < ctc_sets; s++)
        for (int w = nk; w < k; w++) {
          size_t i = (size_t)(s * ways + w);
          if (!c_val[i]) continue;
          if (c_dirty[i]) { st[S_SWITCH_TAG] += tag_bytes; st[S_SWITCH_DIRTY_TAGS]++; }
          c_val[i] = 0; c_dirty[i] = 0;
        }
    }
    k = nk;
  }

  // dirty data lines per physical way, dirty tag entries per CTC way
  void dirty_profile(u32* data16, u32* ctc16) const {
    for (int w = 0; w < ways; w++) { data16[w] = 0; ctc16[w] = 0; }
    for (u64 s = 0; s < sets; s++)
      for (int w = 0; w < ways; w++) {
        size_t i = (size_t)(s * ways + w);
        if (l2_val[i] && l2_dirty[i]) data16[w]++;
      }
    for (u64 s = 0; s < ctc_sets; s++)
      for (int w = 0; w < ways; w++) {
        size_t i = (size_t)(s * ways + w);
        if (c_val[i] && c_dirty[i]) ctc16[w]++;
      }
  }

  // End-of-run flush: write back every dirty L2 data line (through the normal
  // write-back path: tag lookup, DRAM-cache hit -> DRAM write, miss -> SCM
  // write-around), then write back every dirty CTC tag entry (one tag update
  // each). Lines stay valid but become clean. Charged to the ordinary buckets;
  // the driver measures it as a separate delta on a cloned state.
  void flush_all() {
    int dw = ways - k;
    for (u64 s = 0; s < sets; s++)
      for (int w = 0; w < dw; w++) {
        size_t i = (size_t)(s * ways + w);
        if (l2_val[i] && l2_dirty[i]) { l2_dirty[i] = 0; mem_writeback(l2_tag[i]); }
      }
    for (u64 s = 0; s < ctc_sets; s++)
      for (int w = 0; w < k; w++) {
        size_t i = (size_t)(s * ways + w);
        if (c_val[i] && c_dirty[i]) { c_dirty[i] = 0; st[S_TAG_UPDATE] += tag_bytes; }
      }
  }

  int k;
  u64 st[S_N];

 private:
  long long P[P_N];
  u64 sets, line_bytes, dc_bytes, lpd, num_dc, row_lines, ctc_sets, tag_bytes, clk;
  int ways;
  int shift;
  bool write_fetch, dirty_in_tag;
  std::vector<u64> l2_tag, l2_lru, c_tag, c_lru, dc_tag;
  std::vector<u8> l2_val, l2_dirty, c_val, c_dirty, dc_val, dc_dirty;

  // first invalid way (lowest index), else least recently used (lowest index on tie)
  static int victim(const u8* val, const u64* lru, int n) {
    for (int w = 0; w < n; w++) if (!val[w]) return w;
    int v = 0; u64 best = lru[0];
    for (int w = 1; w < n; w++) if (lru[w] < best) { best = lru[w]; v = w; }
    return v;
  }

  // Tag lookup for DRAM row `row`. CTC hit = no DRAM access; miss = one tag probe.
  void tag_lookup(u64 row) {
    if (k > 0) {
      size_t base = (size_t)((row % ctc_sets) * ways);
      for (int w = 0; w < k; w++)
        if (c_val[base + w] && c_tag[base + w] == row) {
          c_lru[base + w] = ++clk; st[S_CTC_HIT]++; return;
        }
      st[S_CTC_MISS]++;
      st[S_TAG_PROBE] += tag_bytes;
      int v = victim(&c_val[base], &c_lru[base], k);
      if (c_val[base + v] && c_dirty[base + v]) st[S_TAG_UPDATE] += tag_bytes;
      c_tag[base + v] = row; c_val[base + v] = 1; c_dirty[base + v] = 0; c_lru[base + v] = ++clk;
    } else {
      st[S_CTC_MISS]++;
      st[S_TAG_PROBE] += tag_bytes;
    }
  }

  // A tag entry changed. With a CTC it becomes dirty in the CTC; without, written to DRAM.
  void tag_update(u64 row) {
    if (k > 0) {
      size_t base = (size_t)((row % ctc_sets) * ways);
      for (int w = 0; w < k; w++)
        if (c_val[base + w] && c_tag[base + w] == row) { c_dirty[base + w] = 1; return; }
    }
    st[S_TAG_UPDATE] += tag_bytes;
  }

  void locate(u64 line, u64* slot, u64* tag, u64* row, int* half) const {
    u64 dcl = line / lpd;
    *half = (int)(line % lpd);
    *slot = dcl % num_dc;
    *tag = dcl / num_dc;
    *row = *slot / row_lines;
  }

  static int popc(u8 v) { int n = 0; while (v) { n += v & 1; v >>= 1; } return n; }

  // L2 read miss (or write miss with write_fetch)
  void mem_read(u64 line) {
    u64 slot, tag, row; int half;
    locate(line, &slot, &tag, &row, &half);
    tag_lookup(row);
    if (dc_val[slot] && dc_tag[slot] == tag) {
      st[S_DC_HIT]++;
      st[S_DRAM_DATA_RD] += line_bytes;
    } else {
      st[S_DC_MISS]++;
      if (dc_val[slot]) {                      // evict old DRAM-cache line
        u64 nd = (u64)popc(dc_dirty[slot]);
        st[S_DRAM_DATA_RD] += nd * line_bytes;
        st[S_SCM_WR] += nd * line_bytes;
      }
      st[S_SCM_RD] += dc_bytes;                // fetch whole DRAM-cache line from SCM
      st[S_DRAM_DATA_WR] += dc_bytes;          // install it in DRAM
      dc_val[slot] = 1; dc_tag[slot] = tag; dc_dirty[slot] = 0;
      tag_update(row);
    }
  }

  // dirty L2 line evicted from L2
  void mem_writeback(u64 line) {
    u64 slot, tag, row; int half;
    locate(line, &slot, &tag, &row, &half);
    tag_lookup(row);
    if (dc_val[slot] && dc_tag[slot] == tag) {
      st[S_WB_DC_HIT]++;
      st[S_DRAM_DATA_WR] += line_bytes;
      u8 bit = (u8)(1u << half);
      if (!(dc_dirty[slot] & bit)) {
        dc_dirty[slot] |= bit;
        if (dirty_in_tag) tag_update(row);
      }
    } else {
      st[S_WB_DC_MISS]++;
      st[S_SCM_WR] += line_bytes;              // write-around to SCM
    }
  }

  // functional effect of a switch-time write-back (bytes already charged to the
  // switch bucket; no extra tag probe is charged -- documented assumption)
  void flush_line_to_dc(u64 line) {
    u64 slot, tag, row; int half;
    locate(line, &slot, &tag, &row, &half);
    if (dc_val[slot] && dc_tag[slot] == tag) dc_dirty[slot] |= (u8)(1u << half);
    else st[S_SWITCH_SCM_WR] += line_bytes;
  }
};

extern "C" {
void* sim_new(const long long* p) { return new Sim(p); }
void* sim_clone(void* h) { return new Sim(*(Sim*)h); }
void sim_free(void* h) { delete (Sim*)h; }
void sim_set_k(void* h, int k) { ((Sim*)h)->set_k(k); }
int sim_get_k(void* h) { return ((Sim*)h)->k; }
void sim_run(void* h, const u64* a, const u8* w, u64 n) { ((Sim*)h)->run(a, w, n); }
void sim_stats(void* h, u64* out) { for (int i = 0; i < S_N; i++) out[i] = ((Sim*)h)->st[i]; }
void sim_dirty_profile(void* h, u32* d, u32* c) { ((Sim*)h)->dirty_profile(d, c); }
void sim_flush_all(void* h) { ((Sim*)h)->flush_all(); }
int sim_nstats() { return S_N; }
int sim_nparams() { return P_N; }
}
