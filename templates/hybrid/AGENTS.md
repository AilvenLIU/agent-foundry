## Python over a native core

The project is C++ first; Python is a thin binding and packaging layer.

- Core algorithms, state, error types, retries and fallbacks live in C++. Python holds the
  bindings, re-exports, `.pyi` stubs, thin CLI dispatch, configuration that feeds C++ structs, and
  tests. If a Python module starts to duplicate native logic, move the logic down. Significant
  logic in Python needs the user's request.
- Design in this order: native interface, implementation and native test, binding, Python test.
- The binding library is nanobind. A fork of an upstream project keeps the upstream's.
- CMake owns the native build, including compile options and dependency discovery.
  scikit-build-core only bridges it into a wheel, and Poetry owns only the virtualenv and Python
  dependencies. No `setup.py`, compiler flags or native dependencies on the Python side.
- The binding target links the same native targets as the native tests.
- Read the `python-bindings` skill before changing `bindings/` or the packaging.

```text
cpp/              native core library        tests/cpp/      native tests (CTest)
bindings/python/  nanobind module           tests/python/   binding tests (pytest)
python/<package>/ thin package that re-exports the module
```

Build and test the native side first, then the Python side:

```bash
poetry install
poetry run cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
poetry run cmake --build build
poetry run ctest --test-dir build --output-on-failure
poetry run pip install -e . --no-build-isolation
poetry run pytest
```

- That editable install is the one use of `pip`. Afterwards an import rebuilds changed native code;
  repeat the install only for new files and changed packaging.
- The build writes `python/<package>/_core_ext.pyi`. Commit it with the binding, and do not edit it.
- Test native logic natively. Python tests cover the boundary: the import, rejected dtypes, shapes
  and devices, error translation, and anything that exists only in Python.
