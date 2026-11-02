#include <cuda_runtime.h>

#include <cmath>
#include <climits>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <fstream>
#include <string>
#include <utility>
#include <vector>

#define CUDA_CHECK(call)                                                     \
  do {                                                                       \
    cudaError_t err = (call);                                                \
    if (err != cudaSuccess) {                                                \
      std::fprintf(stderr, "CUDA error at %s:%d: %s\n", __FILE__, __LINE__, \
                   cudaGetErrorString(err));                                \
      return 1;                                                              \
    }                                                                        \
  } while (0)

struct CsrGraph {
  int n = 0;
  int m = 0;
  std::vector<int> row_offsets;
  std::vector<int> col_indices;
  std::vector<int> out_degree;
};

template <typename T>
static bool read_values(std::ifstream& input, std::vector<T>& values) {
  input.read(reinterpret_cast<char*>(values.data()),
             static_cast<std::streamsize>(values.size() * sizeof(T)));
  return static_cast<bool>(input);
}

static bool load_csr(const std::string& path, CsrGraph& graph) {
  std::ifstream input(path, std::ios::binary);
  if (!input) return false;

  uint32_t n = 0;
  uint32_t m = 0;
  input.read(reinterpret_cast<char*>(&n), sizeof(n));
  input.read(reinterpret_cast<char*>(&m), sizeof(m));
  if (!input || n > static_cast<uint32_t>(INT32_MAX) ||
      m > static_cast<uint32_t>(INT32_MAX)) {
    return false;
  }

  graph.n = static_cast<int>(n);
  graph.m = static_cast<int>(m);
  graph.row_offsets.resize(graph.n + 1);
  graph.col_indices.resize(graph.m);
  graph.out_degree.resize(graph.n);

  return read_values(input, graph.row_offsets) &&
         read_values(input, graph.col_indices) &&
         read_values(input, graph.out_degree);
}

// K1: gather normalized rank contributions for each destination vertex.
__global__ void gather_kernel(const int* row_offsets, const int* col_indices,
                              const int* out_degree, const float* rank,
                              float* gathered, int n) {
  int v = blockIdx.x * blockDim.x + threadIdx.x;
  if (v >= n) return;

  float sum = 0.0f;
  for (int e = row_offsets[v]; e < row_offsets[v + 1]; ++e) {
    int source = col_indices[e];
    int degree = out_degree[source];
    if (degree > 0) sum += rank[source] / degree;
  }
  gathered[v] = sum;
}

// Helper kernel: calculate rank mass belonging to dangling vertices.
__global__ void dangling_kernel(const int* out_degree, const float* rank,
                                float* dangling_sum, int n) {
  int v = blockIdx.x * blockDim.x + threadIdx.x;
  if (v < n && out_degree[v] == 0) atomicAdd(dangling_sum, rank[v]);
}

// K2: apply damping, teleportation, and dangling-vertex redistribution.
__global__ void update_kernel(const float* gathered, const float* dangling_sum,
                              float* next_rank, int n, float damping) {
  int v = blockIdx.x * blockDim.x + threadIdx.x;
  if (v >= n) return;
  float dangling_share = *dangling_sum / n;
  next_rank[v] = (1.0f - damping) / n +
                 damping * (gathered[v] + dangling_share);
}

int main(int argc, char** argv) {
  if (argc < 2 || argc > 3) {
    std::fprintf(stderr, "Usage: %s web-Google.csrbin [iterations]\n", argv[0]);
    return 1;
  }

  CsrGraph graph;
  if (!load_csr(argv[1], graph)) {
    std::fprintf(stderr, "Could not load CSR file: %s\n", argv[1]);
    return 1;
  }

  const float damping = 0.85f;
  const int iterations = argc == 3 ? std::atoi(argv[2]) : 20;
  if (iterations <= 0) {
    std::fprintf(stderr, "iterations must be positive\n");
    return 1;
  }
  const int threads = 256;
  const int blocks = (graph.n + threads - 1) / threads;

  int *d_row_offsets = nullptr, *d_col_indices = nullptr;
  int* d_out_degree = nullptr;
  float *d_rank = nullptr, *d_next_rank = nullptr, *d_gathered = nullptr;
  float* d_dangling_sum = nullptr;

  CUDA_CHECK(cudaMalloc(&d_row_offsets,
                        (graph.n + 1) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_col_indices, graph.m * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_out_degree, graph.n * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_rank, graph.n * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&d_next_rank, graph.n * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&d_gathered, graph.n * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&d_dangling_sum, sizeof(float)));

  CUDA_CHECK(cudaMemcpy(d_row_offsets, graph.row_offsets.data(),
                        (graph.n + 1) * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_col_indices, graph.col_indices.data(),
                        graph.m * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_out_degree, graph.out_degree.data(),
                        graph.n * sizeof(int), cudaMemcpyHostToDevice));

  std::vector<float> initial_rank(graph.n, 1.0f / graph.n);
  CUDA_CHECK(cudaMemcpy(d_rank, initial_rank.data(),
                        graph.n * sizeof(float), cudaMemcpyHostToDevice));

  for (int it = 0; it < iterations; ++it) {
    CUDA_CHECK(cudaMemset(d_dangling_sum, 0, sizeof(float)));
    dangling_kernel<<<blocks, threads>>>(d_out_degree, d_rank,
                                          d_dangling_sum, graph.n);
    CUDA_CHECK(cudaGetLastError());
    gather_kernel<<<blocks, threads>>>(d_row_offsets, d_col_indices,
                                       d_out_degree, d_rank, d_gathered,
                                       graph.n);
    CUDA_CHECK(cudaGetLastError());
    update_kernel<<<blocks, threads>>>(d_gathered, d_dangling_sum,
                                       d_next_rank, graph.n, damping);
    CUDA_CHECK(cudaGetLastError());
    std::swap(d_rank, d_next_rank);
  }
  CUDA_CHECK(cudaDeviceSynchronize());

  std::vector<float> result(graph.n);
  CUDA_CHECK(cudaMemcpy(result.data(), d_rank, graph.n * sizeof(float),
                        cudaMemcpyDeviceToHost));

  double mass = 0.0;
  for (float value : result) mass += value;
  std::printf("vertices=%d edges=%d iterations=%d\n", graph.n, graph.m,
              iterations);
  std::printf("rank_mass=%.9f\n", mass);
  for (int v = 0; v < 5 && v < graph.n; ++v) {
    std::printf("rank[%d]=%.9f\n", v, result[v]);
  }

  cudaFree(d_row_offsets);
  cudaFree(d_col_indices);
  cudaFree(d_out_degree);
  cudaFree(d_rank);
  cudaFree(d_next_rank);
  cudaFree(d_gathered);
  cudaFree(d_dangling_sum);
  return 0;
}
