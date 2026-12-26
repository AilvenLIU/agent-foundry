"""What a generated project contains."""

from pathlib import Path

import init
import pytest
from conftest import call

COMMON = {
    "branch-governance",
    "deploy-service",
    "evidence-governance",
    "roadmap",
    "self-evolving-systems",
    "service-cicd",
}


@pytest.mark.parametrize(
    ("kind", "cuda", "extra", "scaffold"),
    [
        ("python", True, {"python-env"}, "src/python_demo/__init__.py"),
        ("cpp", True, {"cuda"}, "cpp/CMakeLists.txt"),
        ("cpp", False, set(), "cpp/CMakeLists.txt"),
        ("hybrid", True, {"cuda", "python-bindings", "python-env"}, "bindings/python/bindings.cpp"),
        ("hybrid", False, {"python-bindings", "python-env"}, "python/hybrid_demo/__init__.py"),
    ],
)
def test_a_project_has_the_skills_and_files_of_its_kind(
    project, kind: str, cuda: bool, extra: set[str], scaffold: str
) -> None:
    root = project(kind, cuda=cuda)

    skills = {path.name for path in (root / ".agents/skills").iterdir()}
    assert skills == COMMON | extra
    assert {path.name for path in (root / ".claude/skills").iterdir()} == skills
    assert all((root / ".claude/skills" / name / "SKILL.md").is_file() for name in skills)
    assert (root / scaffold).is_file()
    assert not (root / "LICENSE").exists()
    assert not (root / ".claude/settings.local.json").exists()

    tracked = call(root, "git", "ls-files").stdout.split()
    contents = [(root / name).read_text() for name in tracked if (root / name).is_file()]
    for token in ("@PROJECT@", "@PACKAGE@", "@LANGUAGES@"):
        assert not any(token in text for text in [*tracked, *contents])
    if kind != "cpp":
        assert call(root, "ruff", "check", ".").returncode == 0
        assert call(root, "ruff", "format", "--check", ".").returncode == 0
    if kind != "python":
        languages = "CXX CUDA" if cuda else "CXX"
        assert f"LANGUAGES {languages})" in (root / "CMakeLists.txt").read_text()
    assert call(root, "git", "status", "--porcelain").stdout == ""
    assert call(root, "git", "config", "core.hooksPath").stdout.strip() == ".githooks"


def test_a_project_starts_on_develop_with_a_sanitised_master(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    init.create_project(root, "python")

    assert call(root, "git", "symbolic-ref", "--short", "HEAD").stdout.strip() == "develop"
    develop = set(call(root, "git", "ls-tree", "-r", "--name-only", "develop").stdout.split())
    master = set(call(root, "git", "ls-tree", "-r", "--name-only", "master").stdout.split())
    assert {"AGENTS.md", "CLAUDE.md", ".agents/bin/agent-commit"} <= develop
    assert "AGENTS.md" not in master
    assert "CLAUDE.md" not in master
    assert all(not path.startswith(".agents/") for path in master)
    assert ".githooks/pre-commit" in master
    assert ".github/workflows/master-merge-gate.yml" in master
    assert ".github/scripts/run-master-gate.sh" in master
    assert "pyproject.toml" in master
    assert "pyproject.toml" in develop
    merge_base = call(root, "git", "merge-base", "master", "develop").stdout.strip()
    assert merge_base == call(root, "git", "rev-parse", "master").stdout.strip()


def test_a_directory_with_content_is_left_alone(tmp_path: Path) -> None:
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo/notes.txt").write_text("mine")
    with pytest.raises(FileExistsError):
        init.create_project(tmp_path / "demo", "python")
    assert [path.name for path in (tmp_path / "demo").iterdir()] == ["notes.txt"]


def test_an_unusable_name_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not usable"):
        init.create_project(tmp_path / "1 demo", "python")
    assert not (tmp_path / "1 demo").exists()
