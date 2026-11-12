# PageRank Memory-Traffic Workload

## Purpose

This directory contains the PageRank CUDA workload, the Web-Google CSR graph, the trace generator, and the generated memory-access trace used by the kernel-aware memory-hierarchy simulator.

This workload is based on the Web-Google graph:

```text
Vertices:          875,713
Directed edges:    5,105,039
Dangling vertices: 136,259
```

The generated trace is a **CSR-derived model-based memory trace**. It is not a hardware trace captured with NVBit. It uses the real graph and the memory behavior described in `pagerank_csr.cu`, but it models the accesses in Python.

## Files

| File | Description |
|---|---|
| `pagerank_csr.cu` | CUDA PageRank implementation |
| `prepare_csr.py` | Converts the edge-list graph into CSR binary format |
| `gen_pagerank_trace.py` | Generates the simulator-compatible PageRank trace |
| `pagerank.npz` | Final generated memory trace |
| `web-Google.csrbin` | Binary CSR graph used by the generator |
| `web-Google.txt` | Decompressed original edge-list graph |
| `web-Google.txt.gz` | Compressed original edge-list graph |
| `README.md` | This documentation |

## Creating the CSR graph

The original Web-Google graph was downloaded from the Stanford SNAP dataset collection:

```bash
wget -O web-Google.txt.gz \
  https://snap.stanford.edu/data/web-Google.txt.gz
```

The compressed file was decompressed:

```bash
gzip -dk web-Google.txt.gz
```

The existing CSR conversion script was then executed:

```bash
python3 prepare_csr.py \
  web-Google.txt \
  web-Google.csrbin
```

The conversion produced:

```text
vertices=875713 edges=5105039
dangling_vertices=136259
wrote=web-Google.csrbin
```

The binary CSR file contains:

1. `uint32 n`: number of vertices
2. `uint32 m`: number of directed edges
3. `int32 row_ptr[n + 1]`
4. `int32 col_indices[m]`
5. `int32 out_degree[n]`

For destination vertex `v`, its incoming source vertices are stored in:

```text
col_indices[row_ptr[v] : row_ptr[v + 1]]
```

## CUDA kernel mapping

The CUDA program contains three kernels:

```text
dangling_kernel
gather_kernel
update_kernel
```

They execute in this order during each PageRank iteration:

```text
dangling_kernel
        ↓
gather_kernel
        ↓
update_kernel
```

The simulator accepts only two kernel traces: K1 and K2. Therefore, the PageRank trace uses this mapping:

```text
K1 = dangling_kernel followed by gather_kernel
K2 = update_kernel
```

The `dangling_kernel` was included in K1 instead of being silently omitted. This preserves its memory traffic in the simulation.

Because the two kernels are combined into K1, the simulator cannot independently choose a CTC size for `dangling_kernel` and `gather_kernel`.

## Memory behavior modeled

| Array | Kernel | Operation |
|---|---|---|
| `row_offsets` | `gather_kernel` | Read |
| `col_indices` | `gather_kernel` | Read |
| `out_degree` | `dangling_kernel`, `gather_kernel` | Read |
| `rank` | `dangling_kernel`, `gather_kernel` | Read |
| `gathered` | `gather_kernel` | Write |
| `dangling_sum` | `dangling_kernel` | Atomic write |
| `dangling_sum` | `update_kernel` | Read |
| `next_rank` | `update_kernel` | Write |

The CUDA program uses two rank buffers, `rank` and `next_rank`. At the end of every iteration, the pointers are swapped:

```cpp
std::swap(d_rank, d_next_rank);
```

The generator models this by assigning two different synthetic base addresses to the rank buffers and alternating them between iterations.

## Address generation

The simulator requires byte addresses aligned to 128-byte cache lines.

The generator:

1. Assigns each logical array a distinct synthetic device-memory base address.
2. Aligns the array bases to 4 KiB boundaries.
3. Converts four-byte element indices into byte addresses.
4. Aligns the addresses to 128-byte cache-line boundaries.
5. Stores a read/write flag for each address.

The simulator flags use:

```text
wr = 0    read
wr = 1    write
```

The addresses are synthetic model addresses. They are not the actual pointer values returned by `cudaMalloc` during a GPU execution. The purpose is to model the relative memory layout and access behavior needed by the simulator.

## Warp-level model

The generator processes vertices in groups of 32, corresponding to one CUDA warp.

It models the following phases.

### `dangling_kernel`

For each warp, the generator models:

- reading `out_degree[v]`;
- identifying dangling vertices;
- reading `rank[v]` for dangling vertices;
- atomically updating `dangling_sum`.

### `gather_kernel`

For each warp, the generator models:

- reading `row_offsets[v]`;
- reading `row_offsets[v + 1]`;
- reading the relevant `col_indices` entries;
- reading source out-degrees;
- reading source rank values when the source is not dangling;
- writing `gathered[v]`.

### `update_kernel`

For each warp, the generator models:

- reading `gathered[v]`;
- reading `dangling_sum`;
- writing `next_rank[v]`.

The generator groups each warp's accesses to each logical array into coalesced 128-byte cache-line addresses.

The generator does not reproduce exact SASS instruction order, exact block scheduling, or exact SM-level interleaving. Therefore, this is a graph-derived traffic model rather than an exact hardware execution trace.

## Generating the NPZ trace

From the repository root, run:

```bash
cd ~/Desktop/214/project/kernel-aware-memory-hierarchy-validation

env -u LD_LIBRARY_PATH python3 \
  workloads/pagerank/gen_pagerank_trace.py \
  --csr workloads/pagerank/web-Google.csrbin \
  --iterations 50 \
  --out workloads/pagerank/pagerank.npz
```

The generator reported:

```text
graph vertices: 875713
graph edges: 5105039
dangling vertices: 136259
K1 accesses/iteration: 10481304
K2 accesses/iteration: 82101
iterations stored: 50
wrote: workloads/pagerank/pagerank.npz
```

The generated trace file is approximately 56 MB:

```text
workloads/pagerank/pagerank.npz
```

## NPZ format

The NPZ file contains exactly four arrays:

```text
k1_addr
k1_wr
k2_addr
k2_wr
```

The outer arrays are object arrays containing one access array per iteration:

```text
k1_addr: dtype=object, shape=(50,)
k1_wr:   dtype=object, shape=(50,)
k2_addr: dtype=object, shape=(50,)
k2_wr:   dtype=object, shape=(50,)
```

Each inner address array uses unsigned 64-bit values. Each inner read/write array uses unsigned 8-bit values. The address and write arrays have matching lengths for every iteration.

## Static versus dynamic behavior

This trace is dynamic because the rank buffers alternate between two different base addresses:

```text
Iteration 0:
  read rank_a
  write rank_b

Iteration 1:
  read rank_b
  write rank_a
```

The graph itself does not change between iterations. The logical PageRank algorithm also remains the same. The trace is dynamic only because the CUDA implementation swaps the two rank-buffer pointers.

This should not be described as dynamic graph partitioning or changing graph behavior.

## Trace validation

The generated trace was checked for:

- required array names;
- array shapes;
- address/write length matching;
- 128-byte address alignment;
- minimum and maximum addresses;
- read counts;
- write counts;
- iteration count;
- differences between consecutive iterations.

Validation results:

```text
k1_addr: dtype=object, shape=(50,)
k1_wr:   dtype=object, shape=(50,)
k2_addr: dtype=object, shape=(50,)
k2_wr:   dtype=object, shape=(50,)
```

```text
K1:
  iterations:        50
  minimum address:   268435456
  maximum address:   306388992
  unaligned:         0
  length mismatches: 0
  total reads:       521337050
  total writes:      2728150
```

```text
K2:
  iterations:        50
  minimum address:   295870464
  maximum address:   306388992
  unaligned:         0
  length mismatches: 0
  total reads:       2736700
  total writes:      1368350
```

## Simulator validation

The simulator's built-in validation tests were run first:

```bash
cd simulator

env -u LD_LIBRARY_PATH python3 test_sim.py
```

The result was:

```text
RESULT: ALL TESTS PASSED
```

These tests validate L2 reads, L2 hits and misses, CTC tag behavior, dirty data flushing, dirty tag-entry flushing, write-back behavior, switching costs, and agreement between the C++ core and Python reference model.

## PageRank smoke test

A 5-iteration smoke test was run using:

```bash
cd ~/Desktop/214/project/kernel-aware-memory-hierarchy-validation/simulator

/usr/bin/time -p env -u LD_LIBRARY_PATH python3 ctcsim.py \
  --trace ../workloads/pagerank/pagerank.npz \
  --iters 5 \
  --jobs 1 \
  --reverse-check \
  --no-dedupe \
  --out results/pagerank_smoke_5 \
  2>&1 | tee results/pagerank_smoke_5.log
```

The smoke test completed successfully.

Runtime:

```text
real 250.80 seconds
user 80.22 seconds
sys  84.65 seconds
```

The simulator recognized the trace as dynamic:

```text
trace: dynamic (50 iteration traces)
```

It reported:

```text
accesses/iter: K1 10481304, K2 82101
```

The adaptive policy selected:

```text
K1 = 0
K2 = 1
```

The reverse-order trial selected the same pair, so the smoke test did not observe trial-order bias.

The smoke-test output files were written to:

```text
simulator/results/pagerank_smoke_5/
```

These include:

```text
summary.csv
summary.json
ours_iterations.csv
traffic.png
```

## Full 50-iteration test status

A full 50-iteration run was attempted with the memory-safe option `--no-dedupe`. The attempt did not produce simulator results. The output directory remained empty, and the redirected log contained only:

```text
nohup: ignoring input
```

The system journal did not show a confirmed out-of-memory kill for the Python process. Therefore, the cause of the failed full run is currently undetermined.

The 5-iteration smoke test is successful, but the 50-iteration result should not be reported as completed until the full run finishes and produces:

```text
summary.csv
summary.json
ours_iterations.csv
traffic.png
```

## Current reporting limitation

The simulator maintains internal L2 counters, but the current per-iteration CSV does not report raw L2 hit and miss counts.

The current report contains:

- selected K1 and K2 CTC sizes;
- K1 DRAM traffic;
- K2 DRAM traffic;
- switch traffic;
- tag-probe traffic.

It does not currently expose:

```text
L2 read hits
L2 read misses
L2 write hits
L2 write misses
```

The current output therefore shows the DRAM, SCM, tag, and switching consequences of the L2 simulation, but not raw L2 hit/miss counters for every iteration.

## Limitations

This PageRank workload has the following limitations:

1. It is not an NVBit hardware trace.
2. The device-memory base addresses are synthetic.
3. Exact CUDA SASS instruction ordering is not captured.
4. Exact block and SM scheduling is not captured.
5. The simulator accepts only two kernels, so `dangling_kernel` and `gather_kernel` are combined into K1.
6. The workload models the real graph and the code-level memory arrays, but not all hardware-specific effects.
7. The simulator models bytes and cache behavior; it is not a cycle-accurate GPU performance model.
8. A full 50-iteration simulator result is still pending.

## Reproducibility summary

The complete generation sequence is:

```bash
cd ~/Desktop/214/project/kernel-aware-memory-hierarchy-validation/workloads/pagerank

wget -O web-Google.txt.gz \
  https://snap.stanford.edu/data/web-Google.txt.gz

gzip -dk web-Google.txt.gz

env -u LD_LIBRARY_PATH python3 \
  prepare_csr.py \
  web-Google.txt \
  web-Google.csrbin

cd ../..

env -u LD_LIBRARY_PATH python3 \
  workloads/pagerank/gen_pagerank_trace.py \
  --csr workloads/pagerank/web-Google.csrbin \
  --iterations 50 \
  --out workloads/pagerank/pagerank.npz
```

The final simulator workload is:

```text
workloads/pagerank/pagerank.npz
```
