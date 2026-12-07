// PolyBench ATAX on the GPU (y = A^T (A x)), for NVBit hardware traces.
//
// K1 atax_kernel1: thread i walks row i:    tmp[i] += A[i*N + j] * x[j]
// K2 atax_kernel2: thread j walks column j: y[j]   += A[i*N + j] * tmp[i]
//
// Same kernels as PolyBench/GPU atax.cu and workloads/atax/gen_atax_trace.py.
// Between iterations the host normalises y into x (power iteration), so every
// iteration issues the same memory accesses.
//
// Build: nvcc -O2 -lineinfo -std=c++14 -cudart shared atax.cu -o atax
// Run:   ./atax [N] [iterations]   (default N = 2080, 12 iterations)

#include <cuda_runtime.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

#define CUDA_CHECK(call)                                                     \
  do {                                                                       \
    cudaError_t error = (call);                                              \
    if (error != cudaSuccess) {                                              \
      std::fprintf(stderr, "CUDA error at %s:%d: %s\n", __FILE__, __LINE__, \
                   cudaGetErrorString(error));                               \
      return 1;                                                              \
    }                                                                        \
  } while (0)

__global__ void atax_kernel1(const float* a, const float* x, float* tmp, int n) {
  int i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i < n) {
    for (int j = 0; j < n; ++j) tmp[i] += a[i * n + j] * x[j];
  }
}

__global__ void atax_kernel2(const float* a, float* y, const float* tmp, int n) {
  int j = blockIdx.x * blockDim.x + threadIdx.x;
  if (j < n) {
    for (int i = 0; i < n; ++i) y[j] += a[i * n + j] * tmp[i];
  }
}

int main(int argc, char** argv) {
  int n = argc > 1 ? std::atoi(argv[1]) : 2080;
  int iterations = argc > 2 ? std::atoi(argv[2]) : 12;
  if (n < 32 || iterations < 1) {
    std::fprintf(stderr, "Usage: %s [N>=32] [iterations>=1]\n", argv[0]);
    return 1;
  }

  size_t count = static_cast<size_t>(n) * n;
  std::vector<float> host_a(count), host_x(n, 1.0f), host_y(n);
  for (int i = 0; i < n; ++i)
    for (int j = 0; j < n; ++j)
      host_a[static_cast<size_t>(i) * n + j] = static_cast<float>((i + j) % n) / n;

  float *a = nullptr, *x = nullptr, *tmp = nullptr, *y = nullptr;
  CUDA_CHECK(cudaMalloc(&a, count * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&x, n * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&tmp, n * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&y, n * sizeof(float)));
  CUDA_CHECK(cudaMemcpy(a, host_a.data(), count * sizeof(float), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(x, host_x.data(), n * sizeof(float), cudaMemcpyHostToDevice));

  const int threads = 256;
  const int blocks = (n + threads - 1) / threads;
  float norm = 0.0f;
  for (int iteration = 0; iteration < iterations; ++iteration) {
    CUDA_CHECK(cudaMemcpy(tmp, std::vector<float>(n, 0.0f).data(), n * sizeof(float),
                          cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(y, std::vector<float>(n, 0.0f).data(), n * sizeof(float),
                          cudaMemcpyHostToDevice));
    atax_kernel1<<<blocks, threads>>>(a, x, tmp, n);
    CUDA_CHECK(cudaGetLastError());
    atax_kernel2<<<blocks, threads>>>(a, y, tmp, n);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemcpy(host_y.data(), y, n * sizeof(float), cudaMemcpyDeviceToHost));
    norm = 0.0f;
    for (int k = 0; k < n; ++k) norm += host_y[k] * host_y[k];
    norm = std::sqrt(norm);
    for (int k = 0; k < n; ++k) host_x[k] = norm > 0.0f ? host_y[k] / norm : 0.0f;
    CUDA_CHECK(cudaMemcpy(x, host_x.data(), n * sizeof(float), cudaMemcpyHostToDevice));
  }

  std::printf("N=%d iterations=%d norm=%.6f\n", n, iterations, norm);
  cudaFree(a);
  cudaFree(x);
  cudaFree(tmp);
  cudaFree(y);
  return 0;
}
