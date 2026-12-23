# CUDA jobs, build caches and wheels

## GPU jobs

- Compile every shipped architecture in CI. Run device tests on a labelled GPU runner that first
  prints and checks the GPU model, compute capability, driver and toolkit.
- A required GPU job without a suitable runner fails; it does not skip. Make sure a kernel really
  ran: a CPU fallback can hide a missing CUDA extension.

## Cache

- Set `sccache` through `CMAKE_CXX_COMPILER_LAUNCHER` and `CMAKE_CUDA_COMPILER_LAUNCHER`, not by
  wrapping the build. Key on compiler, toolkit, architectures, build type and ABI options.
- Remote cache credentials can write, so forks never receive them.

## Wheels

1. Run the direct CMake build and CTest first.
2. Build each Python ABI and CUDA variant through scikit-build-core in a pinned manylinux image.
3. `auditwheel show`, then `auditwheel repair`, excluding the CUDA runtime libraries.
4. Install the repaired wheel in a clean environment without the source tree and test it there:
   import, error translation, CPU fallback, one GPU smoke test.
5. Publish that file. Never rename a wheel to change its version or tags; set the version before
   building.
