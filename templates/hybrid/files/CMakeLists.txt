cmake_minimum_required(VERSION 3.24)
project(@PROJECT@ VERSION 0.1.0 LANGUAGES @LANGUAGES@)

option(PROJECT_ENABLE_TESTS "Build the native tests" ON)
option(PROJECT_ENABLE_BENCHMARKS "Build the benchmarks" OFF)
option(PROJECT_ENABLE_PYTHON "Build the Python bindings" ON)

set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

include(cmake/Dependencies.cmake)

add_subdirectory(cpp)

if(PROJECT_ENABLE_PYTHON)
  add_subdirectory(bindings/python)
endif()

if(PROJECT_ENABLE_TESTS)
  enable_testing()
  add_subdirectory(tests/cpp)
endif()

if(PROJECT_ENABLE_BENCHMARKS)
  add_subdirectory(benchmarks)
endif()
