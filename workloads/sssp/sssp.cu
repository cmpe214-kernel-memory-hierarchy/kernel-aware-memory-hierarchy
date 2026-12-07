// Pull-style SSSP (Bellman-Ford) on the web-Google graph, for NVBit hardware traces.
//
// Same kernels as workloads/sssp/gen_sssp_trace.py (Pannotia-style min-plus SpMV + update):
//
// K1 sssp_relax_kernel:  thread v takes the minimum of dist[v] and dist[u] + weight[e]
//                        over every incoming edge e = (u -> v); writes dist_new[v]
// K2 sssp_update_kernel: thread v copies dist_new[v] into dist[v] and sets a flag if it changed
//
// The CSR file stores incoming edges (row v lists the sources u), which is what pull-style
// SSSP needs. Edge weights are deterministic: weight[e] = 1 + (e % 7).
// The program runs a fixed number of iterations so the trace length is known in advance.
//
// Build: nvcc -O2 -lineinfo -std=c++14 -cudart shared sssp.cu -o sssp
// Run:   ./sssp web-Google.csrbin [iterations] [source]   (default 12 iterations, source 0)

#include <cuda_runtime.h>

#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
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

const int kInfinity = INT_MAX / 2;

__global__ void sssp_relax_kernel(const int* row_ptr, const int* col, const int* weight,
                                  const int* dist, int* dist_new, int n) {
  int v = blockIdx.x * blockDim.x + threadIdx.x;
  if (v >= n) return;
  int begin = row_ptr[v];
  int end = row_ptr[v + 1];
  int best = dist[v];
  for (int e = begin; e < end; ++e) {
    int u = col[e];
    int w = weight[e];
    int candidate = dist[u] + w;
    if (candidate < best) best = candidate;
  }
  dist_new[v] = best;
}

__global__ void sssp_update_kernel(const int* dist_new, int* dist, int* changed, int n) {
  int v = blockIdx.x * blockDim.x + threadIdx.x;
  if (v >= n) return;
  int value = dist_new[v];
  if (value != dist[v]) {
    dist[v] = value;
    *changed = 1;
  }
}

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "Usage: %s web-Google.csrbin [iterations] [source]\n", argv[0]);
    return 1;
  }
  int iterations = argc > 2 ? std::atoi(argv[2]) : 12;
  int source = argc > 3 ? std::atoi(argv[3]) : 0;

  std::ifstream input(argv[1], std::ios::binary);
  uint32_t n32 = 0, m32 = 0;
  input.read(reinterpret_cast<char*>(&n32), sizeof(n32));
  input.read(reinterpret_cast<char*>(&m32), sizeof(m32));
  if (!input || n32 > static_cast<uint32_t>(INT32_MAX) || m32 > static_cast<uint32_t>(INT32_MAX)) {
    std::fprintf(stderr, "Could not read CSR header: %s\n", argv[1]);
    return 1;
  }
  int n = static_cast<int>(n32), m = static_cast<int>(m32);
  std::vector<int> row_ptr(n + 1), col(m), weight(m);
  input.read(reinterpret_cast<char*>(row_ptr.data()), (n + 1) * sizeof(int));
  input.read(reinterpret_cast<char*>(col.data()), static_cast<size_t>(m) * sizeof(int));
  if (!input || iterations < 1 || source < 0 || source >= n) {
    std::fprintf(stderr, "Could not read CSR data, or bad iterations/source\n");
    return 1;
  }
  for (int e = 0; e < m; ++e) weight[e] = 1 + (e % 7);
  std::vector<int> dist(n, kInfinity);
  dist[source] = 0;

  int *d_row_ptr, *d_col, *d_weight, *d_dist, *d_dist_new, *d_changed;
  CUDA_CHECK(cudaMalloc(&d_row_ptr, (n + 1) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_col, static_cast<size_t>(m) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_weight, static_cast<size_t>(m) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_dist, n * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_dist_new, n * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_changed, sizeof(int)));
  CUDA_CHECK(cudaMemcpy(d_row_ptr, row_ptr.data(), (n + 1) * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_col, col.data(), static_cast<size_t>(m) * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_weight, weight.data(), static_cast<size_t>(m) * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_dist, dist.data(), n * sizeof(int), cudaMemcpyHostToDevice));

  const int threads = 256;
  const int blocks = (n + threads - 1) / threads;
  int changed_iterations = 0;
  for (int iteration = 0; iteration < iterations; ++iteration) {
    int zero = 0, changed = 0;
    CUDA_CHECK(cudaMemcpy(d_changed, &zero, sizeof(int), cudaMemcpyHostToDevice));
    sssp_relax_kernel<<<blocks, threads>>>(d_row_ptr, d_col, d_weight, d_dist, d_dist_new, n);
    CUDA_CHECK(cudaGetLastError());
    sssp_update_kernel<<<blocks, threads>>>(d_dist_new, d_dist, d_changed, n);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemcpy(&changed, d_changed, sizeof(int), cudaMemcpyDeviceToHost));
    if (changed) ++changed_iterations;
  }

  CUDA_CHECK(cudaMemcpy(dist.data(), d_dist, n * sizeof(int), cudaMemcpyDeviceToHost));
  int reached = 0;
  long long total = 0;
  for (int v = 0; v < n; ++v)
    if (dist[v] < kInfinity) {
      ++reached;
      total += dist[v];
    }
  std::printf("vertices=%d edges=%d source=%d iterations=%d changed_iterations=%d reached=%d dist_sum=%lld\n",
              n, m, source, iterations, changed_iterations, reached, total);
  cudaFree(d_row_ptr);
  cudaFree(d_col);
  cudaFree(d_weight);
  cudaFree(d_dist);
  cudaFree(d_dist_new);
  cudaFree(d_changed);
  return 0;
}
