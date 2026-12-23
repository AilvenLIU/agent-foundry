"""Shared helpers: a clean git identity, and projects generated from this repository."""

import subprocess
from collections.abc import Callable
from pathlib import Path

import init
import pytest


@pytest.fixture(autouse=True)
def git_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


@pytest.fixture
def project(tmp_path: Path) -> Callable[..., Path]:
    """Return a function that generates a project and leaves it on a feature branch."""

    def generate(kind: str, *, cuda: bool = True) -> Path:
        target = tmp_path / f"{kind}-demo"
        init.create_project(target, kind, cuda=cuda)
        call(target, "git", "switch", "-qc", "feat/x")
        return target

    return generate


def call(cwd: Path, *command: str) -> subprocess.CompletedProcess[str]:
    """Run a command in `cwd` and return its status with stdout and stderr joined."""
    return subprocess.run(
        command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
