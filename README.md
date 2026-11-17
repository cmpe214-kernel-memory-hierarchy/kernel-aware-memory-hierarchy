# Kernel-Aware Dynamic Memory Hierarchy

CMPE 214 project investigating whether GPU cache resources should be partitioned differently for different kernel memory-access patterns.

## Project goal

This project studies a kernel-aware cache/tag-cache partitioning policy for a GPU memory hierarchy with an L2 cache, tag cache, DRAM cache, and slower backing memory.

We will compare fixed and dynamic partitioning policies across workloads with different memory-access behaviors.

## Project timeline and roles

The submitted project plan uses a five-week schedule. The workload scope was later expanded to include Jacobi/stencil and streaming transform/reduction after professor feedback.

| Week | Dates | Amina | Shweta | Shrivaikunth |
|---|---|---|---|---|
| 1 | Oct 24–30 | Write PageRank in CUDA and test NVBit on Google Colab | Build the L2/CTC/DRAM-cache-tag simulator | Create hand-checked test traces and record the authors' configuration settings |
| 2 | Oct 31–Nov 6 | Collect PageRank K1/K2 memory traces and check whether two iterations have the same accesses | Add CTC switching cost and warm-up processing | Check expected simulator results and measure one full run |
| 3 | Nov 7–13 | Run fixed CTC sizes and find the best fixed size | Run the offline oracle experiment for all kernel-size pairs | Generate graphs from the experimental results |
| 4 | Nov 14–20 | Add the proposed dynamic policy | Fix simulator bugs and connect the policy to the simulator | Run all policies, test reverse CTC-size order, and generate result tables |
| 5 | Nov 21–30 | Report, code cleanup, and slides | Report, code cleanup, and slides | Report, code cleanup, and slides |

The later workload expansion adds Jacobi/stencil and streaming implementation and tracing tasks to this schedule.

## Workloads

We plan to use three workload classes:

1. **PageRank** — irregular graph accesses
   - Dangling-vertex processing
   - Gather
   - Rank update

2. **2D Jacobi/stencil** — regular spatial accesses
   - Stencil computation
   - Error calculation or reduction

3. **Streaming transform and reduction** — sequential/streaming accesses
   - Element-wise transform
   - Reduction

Each workload includes at least two kernels so that the project can compare memory behavior between kernels as well as between workloads.

## PageRank status

The PageRank workload has been implemented and tested on the web-Google graph in CSR format.

- Vertices: 875,713
- Edges: 5,105,039
- Dangling vertices: 136,259
- CUDA kernels: dangling processing, gather, and update
- Correctness testing: passed
- NVBit version used for tracing: 1.7.6
- Trace collected: two PageRank iterations

The two traced iterations produced the same memory-record counts for each kernel. The raw trace still needs to be converted into the input format required by the cache/CTC simulator.

## Additional workload status

Model-based, simulator-ready traces and CUDA reference implementations are now available for:

- **2-D Jacobi:** a regular five-point stencil followed by a residual reduction;
- **CSR SpMV:** an irregular sparse matrix-vector multiply followed by a streaming vector update.

See `workloads/jacobi/`, `workloads/spmv/`, and `docs/JACOBI_SPMV_WORKLOADS.md` for generation commands, modeling assumptions, validation, and initial simulator observations. An RTX 5090 hardware-address tracing workflow is documented in `tools/nvbit/README.md`, with validated results in `docs/NVBIT_VALIDATION.md`.

## Planned experiments

The simulator experiments will compare:

- Fixed partitioning policies: 0, 1, 2, and 4 ways
- Best fixed partitioning policy
- Dynamic per-kernel partitioning
- Oracle policy for comparison

The main metrics will include cache behavior, DRAM traffic, tag-cache traffic, dirty-line flush traffic, and estimated execution cost or time.

## Repository structure

The repository will be organized approximately as follows:

```text
.
├── README.md
├── workloads/
│   ├── pagerank/
│   ├── jacobi/
│   └── streaming/
├── traces/
├── simulator/
├── scripts/
└── docs/
```

Large graph inputs and raw traces may be stored separately or compressed rather than committed directly to GitHub.

## Current next steps

1. Convert the PageRank NVBit trace into simulator-compatible records.
2. Implement and validate the Jacobi/stencil workload.
3. Implement and validate the streaming transform/reduction workload.
4. Collect traces for the additional workloads.
5. Run the cache/CTC simulations and compare the partitioning policies.

## Reproducibility

Record the following for every experiment:

- GPU model
- CUDA version
- NVBit version, when tracing is used
- Input size
- Number of iterations
- Kernel configuration
- Partitioning policy
- Output metrics

## Team

CMPE 214 project team.

