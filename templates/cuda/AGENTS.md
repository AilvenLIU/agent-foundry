## CUDA

- CUDA Toolkit 11.0 minimum, 12+ preferred. Compute capability 7.0 is the floor with a 12.x
  toolkit and 7.5 with 13.x, which dropped Volta. The host compiler must be one nvcc supports.
- `CMAKE_CUDA_ARCHITECTURES` is `native` for local builds and `80 86 89 90` for anything shipped.
  Other architectures are the user's decision.
- Kernels live in `cuda/{include,src}` as `.cuh` and `.cu`, in their own CMake targets.
- Device memory, streams, events and handles are move-only RAII types that know their device.
- Every CUDA call and every kernel launch is checked.
- Label GPU tests `gpu` in CTest. The gate leaves them out, so run `ctest --test-dir build -L gpu`
  yourself after touching a kernel or device memory, and say so if there was no GPU to run on.
- Read the `cuda` skill before writing or reviewing `.cu` or `.cuh` code.
