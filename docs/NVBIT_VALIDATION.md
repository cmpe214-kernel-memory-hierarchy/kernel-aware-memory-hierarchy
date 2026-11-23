# NVBit hardware-trace validation

## Environment

- GPU: NVIDIA GeForce RTX 5090
- Compute capability: 12.0
- NVIDIA driver: 595.99.02
- CUDA toolkit: 12.8.93
- NVBit: 1.8.1, patched as documented in `tools/nvbit/README.md`
- Simulator line size: 128 bytes
- Simulator L2: 4 MiB, 16 ways

The patch and converter were validated on November 15, 2026.

## Validation stages

1. The NVBit patch was applied to a pristine official 1.8.1 archive.
2. The patched `mem_trace.so` was built for `sm_120` with CMake 3.28 and CUDA 12.8.
3. Four-iteration small Jacobi and SpMV traces were captured and converted.
4. Both small NPZ files were accepted by `ctcsim.py`; their working sets fit in L2, so they were pipeline tests only.
5. Full 12-iteration traces with working sets larger than L2 were captured, converted, and simulated with `--no-dedupe --reverse-check`.

The converter's synthetic regression tests passed, including active-mask filtering, per-instruction 128-byte coalescing, read/write flags, multiple iterations, and missing-kernel rejection.

## Full trace properties

| Workload | K1 cache-line accesses/iteration | K2 cache-line accesses/iteration | Raw text | Compressed NPZ |
|---|---:|---:|---:|---:|
| Jacobi 768x768 | 127,156 | 39,168 | 1.1 GiB | 4.8 MiB |
| SpMV 32,768 x 16 | 1,001,783 | 3,072 | 455 MiB | 21 MiB |

The hardware-trace access counts match the corresponding model generators. This checks the modeled warp geometry and memory-reference counts, but the hardware trace additionally preserves the observed NVBit channel order and real CUDA allocation addresses.

CUDA workload outputs were:

```text
Jacobi: grid=768x768 iterations=12 residual_l1=245.982299805
SpMV:   rows=32768 nnz=524288 iterations=12 checksum=32768.000000000
```

The Jacobi residual atomic operation appeared as `REDG...` and was correctly classified as a write.

## Simulator results

> **Status: historical.** The capture and conversion validation above is current. The simulator results below use the
> original adaptive policy, before Ours-SW/Ours-SWP and the flush-only control; rerunning them on the hardware traces
> is listed as future work in `docs/FINAL_RESULTS.md`.

All percentages below use the steady-state window, iterations 5-12, relative to the best fixed policy. Negative is better.

| Workload | Best fixed | Oracle | Ours forward | Ours reverse |
|---|---:|---:|---:|---:|
| Jacobi | `(0,0)` | `(0,0)`, 0.00% | `(0,0)`, -0.45% | `(1,0)`, +3.08% |
| SpMV | `(0,0)` | `(0,1)`, -19.87% | `(0,0)`, +1.16% | `(0,0)`, -0.02% |

### Interpretation

The hardware-driven results do not support a general claim that the adaptive method beats the best fixed allocation.

- Jacobi's forward result is slightly better than fixed, but the reverse trial order selects a different pair and is worse. The policy is trial-order sensitive for this trace.
- SpMV's forward and reverse picks agree, but the adaptive policy is approximately tied with or slightly worse than best fixed.
- SpMV's oracle result shows that `(0,1)` can substantially reduce modeled traffic, but the current profiling score fails to select it. This exposes an opportunity to improve the policy's modeling of cross-kernel cache-state effects.

These are simulator traffic results driven by hardware-captured addresses. They are not measured execution-time improvements on the RTX 5090 because the proposed L2/CTC partition cannot be configured on that GPU.

## Artifact policy

Raw text logs are intentionally not committed because they total roughly 1.5 GiB and include run-specific CUDA virtual addresses. The converter, patch, tests, commands, metadata format, and result summary are reproducible. Hardware NPZ files should only be added after the team decides whether to store them in Git, Git LFS, or external experiment storage.
