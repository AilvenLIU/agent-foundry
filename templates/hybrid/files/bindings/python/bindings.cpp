// Python bindings for the native core: convert, validate, call, translate errors. No logic.
#include <nanobind/nanobind.h>

// NOLINTNEXTLINE(cppcoreguidelines-*): the macro's expansion, not this code
NB_MODULE(_core_ext, module) {
    module.doc() = "@PROJECT@ native bindings";
}
