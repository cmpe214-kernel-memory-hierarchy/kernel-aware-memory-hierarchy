// Breadth-first search on the web-Google graph, for NVBit hardware traces.
//
// Same structure as workloads/bfs/gen_bfs_trace.py: one iteration per BFS level,
// starting from vertex 0, following outgoing edges.
//
// K1 bfs_expand_kernel: one thread per frontier vertex. Reads the frontier entry,
//    the vertex's adjacency bounds, every outgoing neighbor and its visited flag,
//    and appends unvisited neighbors to a candidate list.
// K2 bfs_update_kernel: one thread per candidate. Claims the vertex (marks it
//    visited) and appends it to the next frontier.
//
// Differences from the model trace: visited flags are 4-byte ints (needed for
// atomics; the model uses 1 byte), K1 writes a candidate list and K2 reads it,
// and the order of the next frontier follows the GPU's atomics, not sorted order.
//
// Build: nvcc -O2 -lineinfo -std=c++14 -cudart shared bfs.cu -o bfs
// Run:   ./bfs web-Google.csrbin [source]

#include <cuda_runtime.h>

#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <utility>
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

__global__ void bfs_expand_kernel(const int* frontier, int frontier_size,
                                  const int* out_offsets, const int* out_neighbors,
                                  const int* visited, int* candidates,
                                  int* candidate_count) {
  int position = blockIdx.x * blockDim.x + threadIdx.x;
  if (position >= frontier_size) return;
  int vertex = frontier[position];
  int begin = out_offsets[vertex];
  int end = out_offsets[vertex + 1];
  for (int edge = begin; edge < end; ++edge) {
    int neighbor = out_neighbors[edge];
    if (!visited[neighbor]) {
      int slot = atomicAdd(candidate_count, 1);
      candidates[slot] = neighbor;
    }
  }
}

__global__ void bfs_update_kernel(const int* candidates, int candidate_total,
                                  int* visited, int* next_frontier,
                                  int* next_size) {
  int index = blockIdx.x * blockDim.x + threadIdx.x;
  if (index >= candidate_total) return;
  int vertex = candidates[index];
  if (atomicExch(&visited[vertex], 1) == 0) {
    int slot = atomicAdd(next_size, 1);
    next_frontier[slot] = vertex;
  }
}

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "Usage: %s web-Google.csrbin [source]\n", argv[0]);
    return 1;
  }
  int source = argc > 2 ? std::atoi(argv[2]) : 0;

  std::ifstream input(argv[1], std::ios::binary);
  uint32_t n32 = 0, m32 = 0;
  input.read(reinterpret_cast<char*>(&n32), sizeof(n32));
  input.read(reinterpret_cast<char*>(&m32), sizeof(m32));
  if (!input || n32 > static_cast<uint32_t>(INT32_MAX) || m32 > static_cast<uint32_t>(INT32_MAX)) {
    std::fprintf(stderr, "Could not read CSR header: %s\n", argv[1]);
    return 1;
  }
  int n = static_cast<int>(n32), m = static_cast<int>(m32);
  std::vector<int> in_offsets(n + 1), in_sources(m);
  input.read(reinterpret_cast<char*>(in_offsets.data()), (n + 1) * sizeof(int));
  input.read(reinterpret_cast<char*>(in_sources.data()), static_cast<size_t>(m) * sizeof(int));
  if (!input || source < 0 || source >= n) {
    std::fprintf(stderr, "Could not read CSR data or bad source vertex\n");
    return 1;
  }

  // The file stores incoming edges; build outgoing adjacency, keeping each
  // source's destinations in increasing order (same as the model generator).
  std::vector<int> out_offsets(n + 1, 0), out_neighbors(m);
  for (int e = 0; e < m; ++e) out_offsets[in_sources[e] + 1]++;
  for (int v = 0; v < n; ++v) out_offsets[v + 1] += out_offsets[v];
  std::vector<int> fill(out_offsets.begin(), out_offsets.end() - 1);
  for (int destination = 0; destination < n; ++destination)
    for (int e = in_offsets[destination]; e < in_offsets[destination + 1]; ++e)
      out_neighbors[fill[in_sources[e]]++] = destination;

  int *d_offsets, *d_neighbors, *d_visited, *d_frontier, *d_next, *d_candidates, *d_counts;
  CUDA_CHECK(cudaMalloc(&d_offsets, (n + 1) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_neighbors, static_cast<size_t>(m) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_visited, n * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_frontier, n * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_next, n * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_candidates, static_cast<size_t>(m) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_counts, 2 * sizeof(int)));
  CUDA_CHECK(cudaMemcpy(d_offsets, out_offsets.data(), (n + 1) * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_neighbors, out_neighbors.data(), static_cast<size_t>(m) * sizeof(int),
                        cudaMemcpyHostToDevice));

  std::vector<int> visited(n, 0);
  visited[source] = 1;
  CUDA_CHECK(cudaMemcpy(d_visited, visited.data(), n * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_frontier, &source, sizeof(int), cudaMemcpyHostToDevice));

  const int threads = 256;
  int frontier_size = 1, levels = 0, reached = 1;
  while (frontier_size > 0) {
    int zeros[2] = {0, 0};
    CUDA_CHECK(cudaMemcpy(d_counts, zeros, sizeof(zeros), cudaMemcpyHostToDevice));
    bfs_expand_kernel<<<(frontier_size + threads - 1) / threads, threads>>>(
        d_frontier, frontier_size, d_offsets, d_neighbors, d_visited, d_candidates, d_counts);
    CUDA_CHECK(cudaGetLastError());
    int candidate_total = 0;
    CUDA_CHECK(cudaMemcpy(&candidate_total, d_counts, sizeof(int), cudaMemcpyDeviceToHost));
    int update_blocks = candidate_total > 0 ? (candidate_total + threads - 1) / threads : 1;
    bfs_update_kernel<<<update_blocks, threads>>>(d_candidates, candidate_total, d_visited,
                                                  d_next, d_counts + 1);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemcpy(&frontier_size, d_counts + 1, sizeof(int), cudaMemcpyDeviceToHost));
    std::swap(d_frontier, d_next);
    reached += frontier_size;
    ++levels;
  }

  std::printf("vertices=%d edges=%d source=%d levels=%d reached=%d\n", n, m, source, levels, reached);
  cudaFree(d_offsets);
  cudaFree(d_neighbors);
  cudaFree(d_visited);
  cudaFree(d_frontier);
  cudaFree(d_next);
  cudaFree(d_candidates);
  cudaFree(d_counts);
  return 0;
}
