---
name: cuda
description: Correctness rules and pitfalls for CUDA code. Use when writing, reviewing, testing or debugging .cu or .cuh files, kernels, device memory, streams, GPU numerics or nvcc and CMake CUDA settings.
---

# CUDA

Check NVIDIA's current documentation for instruction, toolkit and architecture support before you
rely on it; it changes with each toolkit.

## Errors

- A launch returns nothing. `cudaGetLastError()` straight after it catches a failed launch only.
  Failures inside a kernel appear at a later synchronisation or API call, possibly in unrelated
  code, so check that call too. To locate one, rerun with `CUDA_LAUNCH_BLOCKING=1`.
- After an illegal access or a device assertion every later call fails. Report it and end the
  process; do not retry in the same context.
- `CUDA_CHECK` throws with file, line and `cudaGetErrorString`. In destructors, and in callbacks
  that run on driver threads, log instead: nothing may throw there.
- A static object that frees device memory can run after the CUDA runtime has shut down. Release
  GPU resources before `main` returns.

## Memory and streams

- An owning type records its device and frees on it. With `cudaMallocAsync` it also records its
  stream: another stream must wait on an event before using the memory, and `cudaFreeAsync` must be
  ordered after every use. `cudaFree` on such memory does not wait for you.
- Pinned host memory must stay valid until the asynchronous copy completes, not just until the call
  returns.
- `__CUDA_ARCH__` guards select code per compiled architecture. Give every guarded branch a
  fallback or a compile-time error, or an unlisted architecture silently gets nothing.
- `cp.async` (compute capability 8.0) is not TMA. TMA is `cp.async.bulk.tensor` and needs 9.0.

## Numerics

- Compare with a reference on the same input: a CPU implementation in double, cuBLAS, cuDNN or
  PyTorch, or a closed form. Without one, test an invariant such as softmax rows summing to 1.
- Default tolerance, relative and absolute: FP32 1e-5, FP16 1e-3, BF16 1e-2, FP8 5e-2; multiply by
  `sqrt(stages)` for fused kernels. Do not loosen one to make a test pass.
- Atomics and parallel reductions add in a different order each run. Use a tolerance, or a
  deterministic variant where bitwise equality is required.
- `-use_fast_math` flushes denormals and lowers the precision of division, square root and
  single-precision functions across the file. Use a fast intrinsic where it was measured to matter.

## Tests

- One case each: size 1 (and 0 if allowed), a size not divisible by the block or tile (1023), a
  power-of-two boundary, an odd inner dimension (63), the largest advertised size.
- After changing a kernel or device memory, run the test binary once under
  `compute-sanitizer --tool memcheck`; add `racecheck` for shared memory, `synccheck` for barriers
  and `initcheck` for uninitialised reads.
- Claim only hardware you ran on. A benchmark warms up, times with CUDA events, and reports the
  median with GPU, driver and toolkit.

## Build

- Pass host compiler flags through nvcc with `-Xcompiler=`.
- With several toolkits installed, set `CMAKE_CUDA_COMPILER` explicitly. Require a minimum version
  in `find_package(CUDAToolkit <version> REQUIRED)`.
- cuDNN, NCCL and TensorRT come without CMake packages: use `find_path` and `find_library` with
  `CUDNN_ROOT`, `NCCL_ROOT` or `TENSORRT_ROOT`, and fail at configure time if the header or the
  library is missing, naming the variable to set.
