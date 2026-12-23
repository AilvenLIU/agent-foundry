## C++

### Toolchain and build

- C++17 minimum, C++20 where the toolchain allows, extensions off. CMake 3.24+ with Ninja. GCC 9+
  or Clang 10+.
- `project(<name> VERSION x.y.z ...)` in the root `CMakeLists.txt` is the only version source.
- CMake owns the native build graph. Build out of source:

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build
ctest --test-dir build --output-on-failure
```

- Heavy translation units run out of memory before they run out of cores. The gate bounds its
  jobs by memory; on a small or shared host set `CMAKE_BUILD_PARALLEL_LEVEL` for your own builds.
- Targets only, with explicit visibility; no directory-wide `include_directories`,
  `add_definitions` or `link_libraries`. Give each layer its own target that links only downwards,
  so an upward include does not compile.
- First-party targets build with `-Wall -Wextra -Wpedantic -Werror`, set `PRIVATE` per target.
  Third-party headers are `SYSTEM` includes.
- Root options: `PROJECT_ENABLE_TESTS` (ON), `PROJECT_ENABLE_BENCHMARKS` (OFF).
- Cross-compilation goes through a toolchain file in `cmake/Toolchains/`.

### Dependencies

- CPM is the only fetch mechanism. With the first dependency, add a pinned `cmake/CPM.cmake`
  release and declare every dependency in `cmake/Dependencies.cmake`. Pin by tag, commit SHA or
  `URL_HASH`, never a branch, and link imported targets (`fmt::fmt`), not paths.
- Do not install C++ libraries with `apt` or `brew`. Compilers, drivers and vendor SDKs are
  prerequisites that CMake discovers and version-checks at configure time.
- Patches go in `3rdparty/patches/`, licence notes in `3rdparty/licenses/`. Conan, vcpkg, Bazel,
  git submodules and large vendored trees are the user's decision.

### Code

- `.clang-format` and `.clang-tidy` are authoritative. Fix real findings; suppress a false
  positive with a specific `NOLINTNEXTLINE(check)` and a reason.
- Files `snake_case` (`.hpp`, `.cpp`), types `PascalCase`, functions and variables `snake_case`,
  members `trailing_`, constants `kPascalCase`, macros `PROJECT_UPPER_CASE`, `#pragma once`.
  Existing code wins where it differs.
- Ownership is RAII: no owning raw pointers, no `new`/`delete` in application code. Destructors
  never throw.
- Errors are exceptions derived from `std::exception`; `catch (...)` only to rethrow.
- Exported symbols, struct layout in public headers, `_GLIBCXX_USE_CXX11_ABI` and install or
  export targets are ABI: do not change them as a side effect.

### Tests

- Register tests with CTest as `tests/cpp/test_<module>.cpp`. Use GoogleTest or Catch2 if the project has
  one; otherwise a `main` that returns non-zero is enough.
- After touching memory handling or threading, run the matching sanitizer once
  (`-fsanitize=address,undefined`, or `thread`).
- Benchmarks (`benchmarks/benchmark_<feature>.cpp`) back performance claims; they are not a gate.
