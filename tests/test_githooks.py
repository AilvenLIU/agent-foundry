"""What the git hooks refuse, in a generated project."""

import pytest
from conftest import call


@pytest.mark.parametrize(
    ("name", "text", "allowed"),
    [
        ("notes.txt", "plain\n", True),
        (".env.example", "KEY=\n", True),
        (".env", "KEY=1\n", False),
        ("deploy/id_ed25519", "x\n", False),
        ("config.txt", "token = ghp_" + "a" * 36 + "\n", False),
        ("config.txt", "-----BEGIN OPENSSH PRIVATE " + "KEY-----\n", False),
    ],
)
def test_staged_secrets_are_refused(project, name: str, text: str, allowed: bool) -> None:
    root = project("python")
    (root / name).parent.mkdir(exist_ok=True)
    (root / name).write_text(text)
    call(root, "git", "add", "-f", name)
    result = call(root, "git", "commit", "-qm", "chore: x")
    assert (result.returncode == 0) == allowed, result.stdout


@pytest.mark.parametrize("branch", ["develop", "master", "main", "release/v1.2.3", "hotfix/v1.2.4"])
def test_a_commit_on_a_protected_branch_is_refused(project, branch: str) -> None:
    root = project("python")
    call(root, "git", "branch", "-f", branch, "develop")
    call(root, "git", "switch", "-q", branch)
    result = call(root, "git", "commit", "-q", "--allow-empty", "-m", "chore: x")
    assert result.returncode != 0
    assert "feature branch" in result.stdout


def test_an_orphan_first_commit_on_a_protected_branch_is_refused(project) -> None:
    root = project("python")
    assert call(root, "git", "checkout", "-q", "--orphan", "hotfix/v9.9.9").returncode == 0
    result = call(root, "git", "commit", "-q", "--allow-empty", "-m", "chore: x")
    assert result.returncode != 0
    assert "feature branch" in result.stdout


@pytest.mark.parametrize(
    ("trailer", "allowed"),
    [
        ("Refs: #12", True),
        ("Co-Authored-By: Someone <someone@example.com>", False),
        ("Claude-Session: https://example.com/1", False),
        ("Generated with [Claude Code](https://example.com)", False),
    ],
)
def test_attribution_lines_are_refused(project, trailer: str, allowed: bool) -> None:
    root = project("python")
    message = f"chore: x\n\n{trailer}"
    result = call(root, "git", "commit", "-q", "--allow-empty", "-m", message)
    assert (result.returncode == 0) == allowed, result.stdout
