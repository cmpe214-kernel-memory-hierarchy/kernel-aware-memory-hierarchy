"""ref_model.py -- slow, independent pure-Python version of the same model (for cross-checking)."""
from ctcsim import IX, NS, PARAM_NAMES


class RefSim:
    def __init__(self, params):
        P = dict(zip(PARAM_NAMES, params))
        self.sets, self.ways, self.line = P["l2_sets"], P["l2_ways"], P["line"]
        self.shift = self.line.bit_length() - 1
        self.dc_bytes, self.num_dc = P["dc_line"], P["num_dc"]
        self.lpd = self.dc_bytes // self.line
        self.row_lines, self.ctc_sets = P["row_lines"], P["ctc_sets"]
        self.tagb, self.k = P["tag_bytes"], P["init_k"]
        self.write_fetch, self.dirty_in_tag = bool(P["write_fetch"]), bool(P["dirty_in_tag"])
        self.clk = 0
        self.st = [0] * NS
        # each entry: [valid, tag, dirty, lru]
        self.l2 = [[[0, 0, 0, 0] for _ in range(self.ways)] for _ in range(self.sets)]
        self.ctc = [[[0, 0, 0, 0] for _ in range(self.ways)] for _ in range(self.ctc_sets)]
        self.dc = [[0, 0, 0] for _ in range(self.num_dc)]          # valid, tag, dirty mask

    def _victim(self, ways, n):
        for w in range(n):
            if not ways[w][0]:
                return w
        v, best = 0, ways[0][3]
        for w in range(1, n):
            if ways[w][3] < best:
                best, v = ways[w][3], w
        return v

    def _loc(self, line):
        dcl = line // self.lpd
        slot = dcl % self.num_dc
        return slot, dcl // self.num_dc, slot // self.row_lines, line % self.lpd

    def _tag_lookup(self, row):
        st = self.st
        if self.k > 0:
            ways = self.ctc[row % self.ctc_sets]
            for w in range(self.k):
                if ways[w][0] and ways[w][1] == row:
                    self.clk += 1; ways[w][3] = self.clk; st[IX["ctc_hit"]] += 1
                    return
            st[IX["ctc_miss"]] += 1; st[IX["tag_probe"]] += self.tagb
            v = self._victim(ways, self.k)
            if ways[v][0] and ways[v][2]:
                st[IX["tag_update"]] += self.tagb
            self.clk += 1
            ways[v] = [1, row, 0, self.clk]
        else:
            st[IX["ctc_miss"]] += 1; st[IX["tag_probe"]] += self.tagb

    def _tag_update(self, row):
        if self.k > 0:
            ways = self.ctc[row % self.ctc_sets]
            for w in range(self.k):
                if ways[w][0] and ways[w][1] == row:
                    ways[w][2] = 1
                    return
        self.st[IX["tag_update"]] += self.tagb

    def _mem_read(self, line):
        st = self.st
        slot, tag, row, half = self._loc(line)
        self._tag_lookup(row)
        e = self.dc[slot]
        if e[0] and e[1] == tag:
            st[IX["dc_hit"]] += 1; st[IX["dram_data_rd"]] += self.line
        else:
            st[IX["dc_miss"]] += 1
            if e[0]:
                nd = bin(e[2]).count("1")
                st[IX["dram_data_rd"]] += nd * self.line; st[IX["scm_wr"]] += nd * self.line
            st[IX["scm_rd"]] += self.dc_bytes; st[IX["dram_data_wr"]] += self.dc_bytes
            self.dc[slot] = [1, tag, 0]
            self._tag_update(row)

    def _mem_wb(self, line):
        st = self.st
        slot, tag, row, half = self._loc(line)
        self._tag_lookup(row)
        e = self.dc[slot]
        if e[0] and e[1] == tag:
            st[IX["wb_dc_hit"]] += 1; st[IX["dram_data_wr"]] += self.line
            bit = 1 << half
            if not (e[2] & bit):
                e[2] |= bit
                if self.dirty_in_tag:
                    self._tag_update(row)
        else:
            st[IX["wb_dc_miss"]] += 1; st[IX["scm_wr"]] += self.line

    def access(self, line, wr):
        st = self.st
        st[IX["accesses"]] += 1
        ways = self.l2[line % self.sets]
        dw = self.ways - self.k
        for w in range(dw):
            if ways[w][0] and ways[w][1] == line:
                self.clk += 1; ways[w][3] = self.clk
                if wr:
                    ways[w][2] = 1
                st[IX["l2_wr_hit" if wr else "l2_rd_hit"]] += 1
                return
        st[IX["l2_wr_miss" if wr else "l2_rd_miss"]] += 1
        if (not wr) or self.write_fetch:
            self._mem_read(line)
        v = self._victim(ways, dw)
        if ways[v][0] and ways[v][2]:
            self._mem_wb(ways[v][1])
        self.clk += 1
        ways[v] = [1, line, 1 if wr else 0, self.clk]

    def run(self, addr, wr):
        for a, w in zip(addr, wr):
            self.access(int(a) >> self.shift, 1 if w else 0)

    def set_k(self, nk):
        st = self.st
        if nk == self.k:
            return
        if nk > self.k:
            for s in range(self.sets):
                for w in range(self.ways - nk, self.ways - self.k):
                    e = self.l2[s][w]
                    if not e[0]:
                        continue
                    if e[2]:
                        st[IX["switch_data"]] += self.line; st[IX["switch_dirty_lines"]] += 1
                        slot, tag, row, half = self._loc(e[1])
                        d = self.dc[slot]
                        if d[0] and d[1] == tag:
                            d[2] |= 1 << half
                        else:
                            st[IX["switch_scm_wr"]] += self.line
                    e[0] = e[2] = 0
        else:
            for s in range(self.ctc_sets):
                for w in range(nk, self.k):
                    e = self.ctc[s][w]
                    if not e[0]:
                        continue
                    if e[2]:
                        st[IX["switch_tag"]] += self.tagb; st[IX["switch_dirty_tags"]] += 1
                    e[0] = e[2] = 0
        self.k = nk

    def flush_all(self):
        """End-of-run flush: dirty L2 data lines, then dirty CTC tag entries."""
        for s in range(self.sets):
            for w in range(self.ways - self.k):
                e = self.l2[s][w]
                if e[0] and e[2]:
                    e[2] = 0
                    self._mem_wb(e[1])
        for s in range(self.ctc_sets):
            for w in range(self.k):
                e = self.ctc[s][w]
                if e[0] and e[2]:
                    e[2] = 0
                    self.st[IX["tag_update"]] += self.tagb

    def dirty_profile(self):
        d = [0] * self.ways; c = [0] * self.ways
        for s in range(self.sets):
            for w in range(self.ways):
                if self.l2[s][w][0] and self.l2[s][w][2]:
                    d[w] += 1
        for s in range(self.ctc_sets):
            for w in range(self.ways):
                if self.ctc[s][w][0] and self.ctc[s][w][2]:
                    c[w] += 1
        return d, c
