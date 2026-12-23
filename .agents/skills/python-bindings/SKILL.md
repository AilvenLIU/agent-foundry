---
name: python-bindings
description: The nanobind boundary between Python and C++/CUDA, and its packaging. Use when writing or reviewing bindings, returning arrays or views to Python, releasing the GIL, translating native errors, or building and shipping wheels with scikit-build-core.
---

# Python bindings with nanobind

A binding converts, validates, calls the native API and translates errors. Anything else belongs in
C++.

## Ownership

- Decide who owns every pointer, view, capsule and callback that crosses. A view into a C++ object
  needs `nb::keep_alive<Nurse, Patient>()` or `nb::rv_policy::reference_internal`. Prefer returning
  a value, `std::unique_ptr` or `std::shared_ptr`.
- A C++ object that stores a Python callback must destroy it with the GIL held. A destructor that
  runs on a native thread is a common crash.
- A native thread does not outlive the module or the object that started it: join it.
- Expose device memory as an opaque handle that carries device, size, dtype and stream, not as an
  integer address.

## GIL

- Release it around native calls that block or take more than about a millisecond, including CUDA
  synchronisation. Copy what you need out of Python objects first.
- `nb::call_guard<nb::gil_scoped_release>()` on a function that touches a Python object inside is a
  crash. Extract the data first, or reacquire.
- Threads that CUDA or the library own, such as `cudaLaunchHostFunc` callbacks, do not hold the
  GIL. Acquire it explicitly or hand the work to a queue.

## Errors

- nanobind translates `std::invalid_argument`, `domain_error`, `length_error` and `range_error` to
  `ValueError`, `out_of_range` to `IndexError`, `overflow_error` to `OverflowError`, `bad_alloc` to
  `MemoryError`, and any other `std::exception` to `RuntimeError`. Register your own types with
  `nb::exception<T>(module, "Name", base)`.
- An exception that leaves a native thread, a destructor or a CUDA callback ends the process.

## Arrays

- State dtype, rank, layout and device in the signature:
  `nb::ndarray<float, nb::shape<-1, 3>, nb::c_contig, nb::device::cpu>`. A mismatch may be converted
  by a silent copy; add `.noconvert()` where a copy would lose writes or hide a wrong dtype.
- The buffer is valid only during the call. Do not keep the pointer, and take a `const` element type
  for read-only input.
- A returned array over memory that C++ allocated needs an owner: an `nb::capsule` with a deleter,
  or a handle to the owning object. Without one it leaks or dangles.
- Do not loop in Python over fine-grained native calls. Expose a batched call.

## Build and wheels

- `STABLE_ABI` gives one wheel for Python 3.12 and later; older versions get a module each.
  Compile definitions come from CMake alone, and `_GLIBCXX_USE_CXX11_ABI` must match any framework
  you link, such as PyTorch.
- `pip install -e . --no-build-isolation` needs the build requirements in the environment; they are
  in the `dev` group.
- Import must work on a machine without a GPU if CUDA is optional. A call that needs the GPU then
  raises a clear error.
- Do not bundle `libcudart`, `libcublas`, `libcudnn` or `libnccl`: exclude them in
  `auditwheel repair` and document the requirement. Mark CUDA variants with a PEP 440 local version
  (`+cu126`), and never rename a wheel.
- Test the wheel itself in a clean environment without the source tree, then publish that file.

## Tests worth writing

Import; a wrong dtype, shape or device is rejected with the right exception; a native error arrives
as the expected type; a view survives its parent, where you added `keep_alive`; concurrent calls,
where you release the GIL. Mark GPU tests `@pytest.mark.gpu`.
