#include <cuda_runtime.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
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

__global__ void jacobi_step(const float* source, float* destination, int n) {
  int x = blockIdx.x * blockDim.x + threadIdx.x;
  int y = blockIdx.y * blockDim.y + threadIdx.y;
  if (x <= 0 || x >= n - 1 || y <= 0 || y >= n - 1) return;
  int index = y * n + x;
  destination[index] = 0.25f *
      (source[index - 1] + source[index + 1] +
       source[index - n] + source[index + n]);
}

__global__ void residual_kernel(const float* source, const float* destination,
                                float* residual, int count) {
  __shared__ float partial[256];
  int global = blockIdx.x * blockDim.x + threadIdx.x;
  float difference = 0.0f;
  if (global < count) difference = fabsf(destination[global] - source[global]);
  partial[threadIdx.x] = difference;
  __syncthreads();
  for (int stride = blockDim.x / 2; stride > 0; stride >>= 1) {
    if (threadIdx.x < stride) partial[threadIdx.x] += partial[threadIdx.x + stride];
    __syncthreads();
  }
  if (threadIdx.x == 0) atomicAdd(residual, partial[0]);
}

int main(int argc, char** argv) {
  int n = argc > 1 ? std::atoi(argv[1]) : 768;
  int iterations = argc > 2 ? std::atoi(argv[2]) : 12;
  if (n < 3 || iterations < 1) {
    std::fprintf(stderr, "Usage: %s [grid-size>=3] [iterations>=1]\n", argv[0]);
    return 1;
  }

  size_t count = static_cast<size_t>(n) * n;
  std::vector<float> host(count, 0.0f);
  for (int i = 0; i < n; ++i) {
    host[i] = host[(n - 1) * n + i] = 1.0f;
    host[i * n] = host[i * n + n - 1] = 1.0f;
  }

  float *source = nullptr, *destination = nullptr, *residual = nullptr;
  CUDA_CHECK(cudaMalloc(&source, count * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&destination, count * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&residual, sizeof(float)));
  CUDA_CHECK(cudaMemcpy(source, host.data(), count * sizeof(float), cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(destination, host.data(), count * sizeof(float), cudaMemcpyHostToDevice));

  dim3 threads(32, 8);
  dim3 blocks((n + threads.x - 1) / threads.x,
              (n + threads.y - 1) / threads.y);
  int reduction_blocks = static_cast<int>((count + 255) / 256);
  float last_residual = 0.0f;
  for (int iteration = 0; iteration < iterations; ++iteration) {
    CUDA_CHECK(cudaMemset(residual, 0, sizeof(float)));
    jacobi_step<<<blocks, threads>>>(source, destination, n);
    CUDA_CHECK(cudaGetLastError());
    residual_kernel<<<reduction_blocks, 256>>>(source, destination, residual,
                                                static_cast<int>(count));
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemcpy(&last_residual, residual, sizeof(float), cudaMemcpyDeviceToHost));
    std::swap(source, destination);
  }

  std::printf("grid=%dx%d iterations=%d residual_l1=%.9f\n",
              n, n, iterations, last_residual);
  cudaFree(source);
  cudaFree(destination);
  cudaFree(residual);
  return 0;
}
