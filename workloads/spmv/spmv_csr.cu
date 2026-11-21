#include <cuda_runtime.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <set>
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

__global__ void spmv_kernel(const int* row_ptr, const int* columns,
                            const float* values, const float* x,
                            float* y, int rows) {
  int row = blockIdx.x * blockDim.x + threadIdx.x;
  if (row >= rows) return;
  float sum = 0.0f;
  for (int edge = row_ptr[row]; edge < row_ptr[row + 1]; ++edge)
    sum += values[edge] * x[columns[edge]];
  y[row] = sum;
}

__global__ void vector_update(float* x, const float* y, int rows) {
  int row = blockIdx.x * blockDim.x + threadIdx.x;
  if (row < rows) x[row] = 0.1f * x[row] + 0.9f * y[row];
}

int main(int argc, char** argv) {
  int rows = argc > 1 ? std::atoi(argv[1]) : 32768;
  int nnz_per_row = argc > 2 ? std::atoi(argv[2]) : 16;
  int iterations = argc > 3 ? std::atoi(argv[3]) : 12;
  if (rows < 1 || nnz_per_row < 1 || nnz_per_row > rows || iterations < 1) {
    std::fprintf(stderr, "Usage: %s [rows] [1<=nnz-per-row<=rows] [iterations]\n", argv[0]);
    return 1;
  }

  int nnz = rows * nnz_per_row;
  std::vector<int> row_ptr(rows + 1), columns(nnz);
  std::vector<float> values(nnz, 1.0f / nnz_per_row), x(rows, 1.0f);
  for (int row = 0; row <= rows; ++row) row_ptr[row] = row * nnz_per_row;
  for (int row = 0; row < rows; ++row) {
    std::set<int> selected{row};
    uint32_t state = 214u ^ (static_cast<uint32_t>(row + 1) * 0x9E3779B9u);
    while (static_cast<int>(selected.size()) < nnz_per_row) {
      state = 1664525u * state + 1013904223u;
      selected.insert(static_cast<int>(state % static_cast<uint32_t>(rows)));
    }
    std::copy(selected.begin(), selected.end(), columns.begin() + row * nnz_per_row);
  }

  int *d_row_ptr = nullptr, *d_columns = nullptr;
  float *d_values = nullptr, *d_x = nullptr, *d_y = nullptr;
  CUDA_CHECK(cudaMalloc(&d_row_ptr, (rows + 1) * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_columns, nnz * sizeof(int)));
  CUDA_CHECK(cudaMalloc(&d_values, nnz * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&d_x, rows * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&d_y, rows * sizeof(float)));
  CUDA_CHECK(cudaMemcpy(d_row_ptr, row_ptr.data(), (rows + 1) * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_columns, columns.data(), nnz * sizeof(int), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_values, values.data(), nnz * sizeof(float), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_x, x.data(), rows * sizeof(float), cudaMemcpyHostToDevice));

  int blocks = (rows + 255) / 256;
  for (int iteration = 0; iteration < iterations; ++iteration) {
    spmv_kernel<<<blocks, 256>>>(d_row_ptr, d_columns, d_values, d_x, d_y, rows);
    CUDA_CHECK(cudaGetLastError());
    vector_update<<<blocks, 256>>>(d_x, d_y, rows);
    CUDA_CHECK(cudaGetLastError());
  }
  CUDA_CHECK(cudaDeviceSynchronize());
  CUDA_CHECK(cudaMemcpy(x.data(), d_x, rows * sizeof(float), cudaMemcpyDeviceToHost));
  double checksum = 0.0;
  for (float value : x) checksum += value;
  std::printf("rows=%d nnz=%d iterations=%d checksum=%.9f\n",
              rows, nnz, iterations, checksum);
  cudaFree(d_row_ptr);
  cudaFree(d_columns);
  cudaFree(d_values);
  cudaFree(d_x);
  cudaFree(d_y);
  return 0;
}
