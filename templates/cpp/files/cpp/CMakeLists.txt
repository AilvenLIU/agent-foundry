# Header-only until the first source file arrives; then drop INTERFACE for PRIVATE or PUBLIC.
add_library(@PACKAGE@_core INTERFACE)
target_compile_features(@PACKAGE@_core INTERFACE cxx_std_17)
target_include_directories(@PACKAGE@_core INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/include)
