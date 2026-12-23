"""The three-way sync, against a small stand-in for the foundry's history."""

from pathlib import Path

import pytest
import sync
from conftest import call

LINES = "".join(f"line {number}\n" for number in range(1, 11))


def commit(root: Path, files: dict[str, str | None]) -> str:
    """Write files (None deletes, '-> x' links to x), commit them and return the commit."""
    root.mkdir(exist_ok=True)
    call(root, "git", "init", "-q")
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        if text is not None and text.startswith("-> "):
            path.symlink_to(text.removeprefix("-> "))
        elif text is not None:
            path.write_text(text)
    call(root, "git", "add", "-A")
    call(root, "git", "commit", "-qm", "x")
    return call(root, "git", "rev-parse", "HEAD").stdout.strip()


@pytest.fixture
def foundry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(sync, "FOUNDRY", tmp_path / "foundry")
    return tmp_path / "foundry"


def test_each_file_takes_the_side_that_changed(tmp_path: Path, foundry: Path) -> None:
    names = ("update", "custom", "merge", "conflict", "gone", "gone-custom", "deleted")
    old = {f".agents/{name}": LINES for name in names}
    repo, reference = tmp_path / "repo", tmp_path / "reference"
    base = commit(foundry, old)
    commit(
        repo,
        {
            **old,
            ".agents/custom": LINES + "repo\n",
            ".agents/merge": "repo\n" + LINES,
            ".agents/conflict": LINES.replace("line 5", "repo 5"),
            ".agents/gone-custom": LINES + "repo\n",
            ".agents/deleted": None,
            ".agents/own": "own\n",
        },
    )
    commit(
        reference,
        {
            ".agents/update": LINES + "template\n",
            ".agents/custom": LINES,
            ".agents/merge": LINES + "template\n",
            ".agents/conflict": LINES.replace("line 5", "template 5"),
            ".agents/deleted": LINES,
            ".agents/new": "new\n",
        },
    )

    report = sync.sync(repo, reference, base)

    assert report == {
        "added": [".agents/new"],
        "updated": [".agents/update"],
        "merged": [".agents/merge"],
        "kept (customised)": [".agents/custom"],
        "kept (repo-owned)": [".agents/own"],
        "kept (customised, template dropped it)": [".agents/gone-custom"],
        "removed (template dropped it)": [".agents/gone"],
        "skipped (repo deleted it)": [".agents/deleted"],
        "CONFLICT (markers left)": [".agents/conflict"],
    }
    assert (repo / ".agents/update").read_text() == LINES + "template\n"
    assert (repo / ".agents/custom").read_text() == LINES + "repo\n"
    assert (repo / ".agents/merge").read_text() == "repo\n" + LINES + "template\n"
    assert "<<<<<<<" in (repo / ".agents/conflict").read_text()
    assert not (repo / ".agents/gone").exists()
    assert not (repo / ".agents/deleted").exists()


def test_a_skill_directory_becomes_a_symlink_unless_customised(
    tmp_path: Path, foundry: Path
) -> None:
    old = {".claude/skills/a/SKILL.md": "a\n", ".claude/skills/b/SKILL.md": "b\n"}
    repo, reference = tmp_path / "repo", tmp_path / "reference"
    base = commit(foundry, old)
    commit(repo, {**old, ".claude/skills/b/SKILL.md": "repo\n"})
    links = {f".claude/skills/{name}": f"-> ../../.agents/skills/{name}" for name in "ab"}
    commit(reference, {**links, ".agents/skills/a/SKILL.md": "a\n"})

    report = sync.sync(repo, reference, base)

    assert (repo / ".claude/skills/a").is_symlink()
    assert (repo / ".claude/skills/a/SKILL.md").read_text() == "a\n"
    assert (repo / ".claude/skills/b/SKILL.md").read_text() == "repo\n"
    assert report["CONFLICT (repo directory at a template path)"] == [".claude/skills/b"]


def test_the_base_is_the_commit_that_shares_most_files(tmp_path: Path, foundry: Path) -> None:
    files = {f".agents/{name}": f"{name}\n" for name in "abcd"}
    commit(foundry, {**files, ".agents/a": "older\n"})
    expected = commit(foundry, files)
    # The newest commit is small, so it also differs from the repo in few files.
    commit(foundry, {f".agents/{name}": None for name in "bcd"})
    commit(tmp_path / "repo", {**files, ".agents/d": "repo\n"})

    assert expected.startswith(sync.detect_base(tmp_path / "repo"))
