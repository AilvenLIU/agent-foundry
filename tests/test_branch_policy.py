"""The master merge gate and the release branch builder."""

import importlib.util
from pathlib import Path

import pytest
from conftest import call

GATE = Path(__file__).resolve().parents[1] / ".github/scripts/master-merge-gate.py"


def load_gate():
    spec = importlib.util.spec_from_file_location("master_merge_gate", GATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = load_gate()


def prepare_release(root: Path, version: str) -> tuple[str, str]:
    """Bump the version on the feature branch, merge to develop and prepare the release."""
    pyproject = root / "pyproject.toml"
    old = pyproject.read_text()
    pyproject.write_text(old.replace('version = "0.1.0"', f'version = "{version}"'))
    call(root, "git", "add", "-A")
    assert call(root, "git", "commit", "-qm", "feat: bump").returncode == 0
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    assert call(root, "git", "merge", "-q", "feat/x").returncode == 0
    result = call(root, ".agents/bin/agent-release", "prepare")
    assert result.returncode == 0, result.stdout
    source = call(root, "git", "rev-parse", "develop").stdout.strip()
    return source, result.stdout


def event(root: Path, head_ref: str, body: str) -> dict:
    head_sha = call(root, "git", "rev-parse", "pr-head").stdout.strip()
    master_sha = call(root, "git", "rev-parse", "master").stdout.strip()
    name = "owner/demo"
    return {
        "pull_request": {
            "base": {"ref": "master", "sha": master_sha, "repo": {"full_name": name}},
            "head": {"ref": head_ref, "sha": head_sha, "repo": {"full_name": name}},
            "body": body,
        }
    }


def test_prepare_projects_develop_without_development_paths(project) -> None:
    root = project("python")
    (root / "src/python_demo/core.py").write_text('"""Core."""\n')
    source, output = prepare_release(root, "0.2.0")

    assert f"Develop-Source-SHA: {source}" in output
    assert call(root, "git", "rev-parse", "release/v0.2.0^").stdout.strip() == source
    develop = gate.tree_entries(root, source)
    release = gate.tree_entries(root, "release/v0.2.0")
    assert set(release) == {path for path in develop if not gate.is_development_only_path(path)}
    assert "src/python_demo/core.py" in release
    assert "AGENTS.md" not in release
    assert ".githooks/pre-commit" in release

    again = call(root, ".agents/bin/agent-release", "prepare")
    assert again.returncode != 0
    assert "already exists" in again.stdout


def test_first_release_may_use_the_initial_version(project) -> None:
    root = project("python")
    assert call(root, "git", "switch", "-q", "develop").returncode == 0

    result = call(root, ".agents/bin/agent-release", "prepare")

    assert result.returncode == 0, result.stdout
    assert "release/v0.1.0" in result.stdout
    assert call(root, "git", "rev-parse", "--verify", "release/v0.1.0").returncode == 0


def test_prepare_refuses_a_version_below_master(project) -> None:
    root = project("python")
    pyproject = root / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('version = "0.1.0"', 'version = "0.0.9"'))
    call(root, "git", "add", "-A")
    assert call(root, "git", "commit", "-qm", "feat: down").returncode == 0
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    assert call(root, "git", "merge", "-q", "feat/x").returncode == 0

    result = call(root, ".agents/bin/agent-release", "prepare")

    assert result.returncode != 0
    assert "strictly greater" in result.stdout


def test_prepare_refuses_reusing_a_released_version(project) -> None:
    root = project("python")
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    master = call(root, "git", "rev-parse", "master").stdout.strip()
    tree = call(root, "git", "rev-parse", "master^{tree}").stdout.strip()
    merged = call(root, "git", "commit-tree", tree, "-p", master, "-m", "merge").stdout.strip()
    assert call(root, "git", "update-ref", "refs/heads/master", merged).returncode == 0

    result = call(root, ".agents/bin/agent-release", "prepare")

    assert result.returncode != 0
    assert "strictly greater" in result.stdout


def test_prepare_refuses_an_existing_release_tag(project) -> None:
    root = project("python")
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    assert call(root, "git", "tag", "release-v0.1.0").returncode == 0

    result = call(root, ".agents/bin/agent-release", "prepare")

    assert result.returncode != 0
    assert "already exists" in result.stdout


def test_gate_accepts_a_prepared_release_pr(project) -> None:
    root = project("python")
    source, _ = prepare_release(root, "0.2.0")
    call(root, "git", "branch", "-f", "pr-head", "release/v0.2.0")
    body = f"Develop-Source-SHA: {source}"

    assert gate.validate_event(root, event(root, "release/v0.2.0", body)) == []

    assert call(root, "git", "tag", "release-v0.2.0").returncode == 0
    tagged = gate.validate_event(root, event(root, "release/v0.2.0", body))
    assert any("already exists" in item for item in tagged)

    develop_tree = call(root, "git", "rev-parse", "develop^{tree}").stdout.strip()
    full = call(root, "git", "commit-tree", develop_tree, "-p", source, "-m", "full").stdout.strip()
    call(root, "git", "branch", "-f", "pr-head", full)
    violations = gate.validate_event(root, event(root, "release/v0.2.0", body))
    assert any("development-stage path is forbidden" in item for item in violations)


def test_gate_rejects_a_source_that_is_not_a_release_branch(project) -> None:
    root = project("python")
    violations = gate.validate_event(root, event(root, "feat/x", ""))
    assert any("master accepts only" in item for item in violations)


def test_gate_requires_the_hotfix_tradeoff_field(project) -> None:
    root = project("python")
    call(root, "git", "switch", "-q", "-c", "feat/hotfix", "master")
    pyproject = root / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('version = "0.1.0"', 'version = "0.2.1"'))
    call(root, "git", "add", "-A")
    assert call(root, "git", "commit", "-qm", "fix: urgent").returncode == 0
    call(root, "git", "branch", "-f", "pr-head", "feat/hotfix")

    missing = gate.validate_event(root, event(root, "hotfix/v0.2.1", "no field"))
    assert any("Hotfix-Validation-Tradeoff" in item for item in missing)
    present = event(root, "hotfix/v0.2.1", "Hotfix-Validation-Tradeoff: lint and unit tests only")
    assert gate.validate_event(root, present) == []


def test_projection_rejects_changes_and_unlisted_deletions() -> None:
    source = {
        "a.py": ("100644", "blob", "1"),
        "b.py": ("100644", "blob", "2"),
        "AGENTS.md": ("100644", "blob", "3"),
    }
    release = {"a.py": ("100644", "blob", "9")}
    violations = gate.validate_projection(source, release)
    assert any("changes a path" in item for item in violations)
    assert any("deletes a path outside" in item for item in violations)


@pytest.mark.parametrize(
    ("head_ref", "head_manifests", "master_manifests", "allow_equal", "expected"),
    [
        (
            "release/v0.2.0",
            {"pyproject.toml": '[project]\nversion = "0.2.0"\n'},
            {"pyproject.toml": '[project]\nversion = "0.1.0"\n'},
            False,
            None,
        ),
        (
            "release/v0.1.0",
            {"pyproject.toml": '[project]\nversion = "0.1.0"\n'},
            {"pyproject.toml": '[project]\nversion = "0.1.0"\n'},
            False,
            "strictly greater",
        ),
        (
            "release/v0.1.0",
            {"pyproject.toml": '[project]\nversion = "0.1.0"\n'},
            {"pyproject.toml": '[project]\nversion = "0.1.0"\n'},
            True,
            None,
        ),
        (
            "release/v1.2.0",
            {
                "CMakeLists.txt": "project(x VERSION 1.2.0 LANGUAGES CXX)\n",
                "pyproject.toml": '[project]\nversion = "1.1.0"\n',
            },
            {},
            False,
            "must equal",
        ),
    ],
)
def test_version_identity(
    head_ref, head_manifests, master_manifests, allow_equal, expected
) -> None:
    violations = gate.validate_version(
        head_ref, head_manifests, master_manifests, allow_equal=allow_equal
    )
    if expected is None:
        assert violations == []
    else:
        assert any(expected in item for item in violations)


def test_the_project_rules_list_every_forbidden_path() -> None:
    rules = (GATE.parents[2] / "templates/common/AGENTS.md").read_text()
    for name in gate.DEVELOPMENT_ONLY_ROOTS:
        assert f"`{name}/`" in rules
    for name in gate.DEVELOPMENT_ONLY_FILES:
        assert f"`{name}`" in rules
    assert "`docs/changelog/`" in rules
