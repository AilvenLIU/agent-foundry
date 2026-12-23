# Without SABIModule, STABLE_ABI is ignored and the abi3 wheel holds a version-specific module.
find_package(
  Python 3.10
  REQUIRED COMPONENTS Interpreter Development.Module
  OPTIONAL_COMPONENTS Development.SABIModule)
execute_process(
  COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir
  OUTPUT_STRIP_TRAILING_WHITESPACE
  OUTPUT_VARIABLE nanobind_ROOT
  COMMAND_ERROR_IS_FATAL ANY)
find_package(nanobind CONFIG REQUIRED)

nanobind_add_module(_core_ext STABLE_ABI bindings.cpp)
target_link_libraries(_core_ext PRIVATE @PACKAGE@_core)
install(TARGETS _core_ext DESTINATION @PACKAGE@)

# The stub is committed: mypy reads it, and a review shows how the native interface changed.
nanobind_add_stub(
  _core_ext_stub
  MODULE _core_ext
  OUTPUT ${PROJECT_SOURCE_DIR}/python/@PACKAGE@/_core_ext.pyi
  PYTHON_PATH $<TARGET_FILE_DIR:_core_ext>
  DEPENDS _core_ext)
