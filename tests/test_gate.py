"""The gate and the commit wrapper, in generated projects."""

import shutil
from pathlib import Path

import pytest
from conftest import call

GATE = ".agents/bin/agent-precommit"
NATIVE_TOOLS = ("cmake", "ninja", "c++", "clang-format", "clang-tidy")


def write(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


def test_a_change_without_code_runs_nothing(project) -> None:
    root = project("python")
    write(root, {"README.md": "# Changed\n"})
    result = call(root, GATE)
    assert result.returncode == 0
    assert "==" not in result.stdout


def test_python_is_formatted_checked_and_tested(project) -> None:
    root = project("python")
    module = "src/python_demo/core.py"
    test = '"""Tests."""\n\n\ndef test_it() -> None:\n    assert 1 + 1 == {}\n'
    write(root, {module: '"""Core."""\nVALUE   =  1\n', "tests/test_core.py": test.format(2)})
    assert call(root, ".agents/bin/agent-commit", "-m", "feat: x", "src", "tests").returncode == 0
    assert (root / module).read_text() == '"""Core."""\n\nVALUE = 1\n'
    assert call(root, "git", "status", "--porcelain").stdout == ""

    write(root, {module: '"""Core."""\n\nimport os\n\nVALUE: str = 1\n'})
    write(root, {"tests/test_core.py": test.format(3)})
    result = call(root, ".agents/bin/agent-commit", "-m", "feat: y", "src", "tests")
    assert result.returncode != 0
    assert "gate FAILED: ruff check, mypy, pytest" in result.stdout
    assert call(root, "git", "log", "-1", "--format=%s").stdout.strip() == "feat: x"


@pytest.mark.skipif(not all(map(shutil.which, NATIVE_TOOLS)), reason="needs a C++ toolchain")
def test_native_code_is_built_tested_and_linted(project) -> None:
    root = project("cpp", cuda=False)
    test = "// Checks arithmetic.\nint main() {{ return 1 + 1 == {} ? 0 : 1; }}\n"
    cmake = (root / "tests/cpp/CMakeLists.txt").read_text()
    register = "add_executable(sum sum.cpp)\nadd_test(NAME sum COMMAND sum)\n"
    write(root, {"tests/cpp/CMakeLists.txt": cmake + register, "tests/cpp/sum.cpp": test.format(2)})
    result = call(root, GATE)
    assert result.returncode == 0, result.stdout
    assert "== clang-tidy" in result.stdout

    write(root, {"tests/cpp/sum.cpp": test.format(3)})
    result = call(root, GATE)
    assert result.returncode != 0
    assert "gate FAILED: ctest" in result.stdout
