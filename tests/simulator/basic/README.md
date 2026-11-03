# Basic Simulator Tests

These small NumPy trace files validate the basic functionality of the L2/CTC simulator. They use the four required arrays:

- `k1_addr`: K1/Gather memory addresses
- `k1_wr`: K1 read/write flags
- `k2_addr`: K2/Update memory addresses
- `k2_wr`: K2 read/write flags

Address rules:

- `wr=0` means read.
- `wr=1` means write.
- Addresses are byte addresses aligned to 128-byte L2 cache lines.

Run the commands from `~/ctcsim`. Place or copy the selected `.npz` file into `~/ctcsim/traces/` first.

## 01_single_read.npz

**Purpose:** Smoke test for NPZ loading and kernel separation.

- K1: one read to `0x1000`
- K2: one read to `0x2000`

Expected behavior:

- The simulator should load the file and recognize both kernels.
- With warm-up, the baseline traffic may be zero.
- Percentage improvement should be reported as `N/A`, not cause a divide-by-zero error.

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/01_single_read.npz \
  --iters 1 \
  --jobs 1 \
  --out results/01_single_read
```

## 02_capacity_miss.npz

**Purpose:** Test nonzero traffic with a working set larger than the 4 MiB L2 cache.

- K1: 40,000 unique read addresses
- K2: 40,000 unique read addresses from a separate address range
- Total: 80,000 read accesses

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/02_capacity_miss.npz \
  --iters 2 \
  --jobs 1 \
  --out results/02_capacity_miss
```

## 03_read_write_capacity.npz

**Purpose:** Test read/write flags and dirty-line tracking with a large working set.

- K1: 40,000 reads followed by writes to the same 40,000 lines
- K2: 40,000 reads from a separate address range
- Total: 120,000 accesses

This test does not yet validate switching write-back cost.

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/03_read_write_capacity.npz \
  --iters 2 \
  --jobs 1 \
  --out results/03_read_write_capacity
```

## 04_kernel_reuse_capacity.npz

**Purpose:** Test whether cache state is preserved across the K1/K2 kernel boundary.

- K1: 40,000 reads
- K2: reads the same 40,000 addresses
- The working set is larger than the 4 MiB L2 capacity.

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/04_kernel_reuse_capacity.npz \
  --iters 2 \
  --jobs 1 \
  --out results/04_kernel_reuse_capacity
```

## 05_nonsequential_capacity.npz

**Purpose:** Compare nonsequential access ordering with the sequential capacity test.

- K1: 40,000 unique read addresses in a deterministic nonsequential order
- K2: 40,000 unique read addresses in a separate deterministic nonsequential order
- A fixed random seed is used, so the test is reproducible.

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/05_nonsequential_capacity.npz \
  --iters 2 \
  --jobs 1 \
  --out results/05_nonsequential_capacity
```

## 06_partial_kernel_overlap.npz

**Purpose:** Test partial reuse and replacement across the K1/K2 kernel boundary.

- K1: reads lines 0–39,999
- K2: reuses lines 20,000–39,999 and introduces new lines 40,000–59,999
- All accesses are reads and 128-byte aligned.

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/06_partial_kernel_overlap.npz \
  --iters 2 \
  --jobs 1 \
  --out results/06_partial_kernel_overlap
```

## 07_alternating_rw_capacity.npz

**Purpose:** Test mixed read/write ordering and dirty-line tracking with a large working set.

- K1: read, write, read, write, and so on
- K2: write, read, write, read, and so on
- 40,000 accesses per kernel
- All addresses are 128-byte aligned.

This test does not yet validate switching write-back cost.

Run:

```bash
env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace traces/07_alternating_rw_capacity.npz \
  --iters 2 \
  --jobs 1 \
  --out results/07_alternating_rw_capacity
```

## Testing notes

- Use `--jobs 1` while debugging so results are easier to inspect.
- These tests do not yet test switching cost, dirty-line write-backs caused by partition changes, dynamic policy, or oracle policy.
- After the basic tests pass, run the full PageRank trace with the normal 50-iteration configuration.
