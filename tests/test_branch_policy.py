"""The master merge gate, the release branch builder and the workflow's runner."""

import importlib.util
import json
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


def event(
    root: Path,
    head_ref: str,
    body: str,
    *,
    head_repo: str = "owner/demo",
    head_sha: str | None = None,
    master_sha: str | None = None,
) -> dict:
    head_sha = head_sha or call(root, "git", "rev-parse", "pr-head").stdout.strip()
    master_sha = master_sha or call(root, "git", "rev-parse", "master").stdout.strip()
    return {
        "pull_request": {
            "base": {"ref": "master", "sha": master_sha, "repo": {"full_name": "owner/demo"}},
            "head": {"ref": head_ref, "sha": head_sha, "repo": {"full_name": head_repo}},
            "body": body,
        }
    }


def child_of_master(root: Path, tree: str) -> str:
    """Create a commit with `tree` as a child of master and make it the master tip."""
    master = call(root, "git", "rev-parse", "master").stdout.strip()
    merged = call(root, "git", "commit-tree", tree, "-p", master, "-m", "merge").stdout.strip()
    assert call(root, "git", "update-ref", "refs/heads/master", merged).returncode == 0
    return merged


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
    tree = call(root, "git", "rev-parse", "master^{tree}").stdout.strip()
    child_of_master(root, tree)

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


def test_prepare_refuses_an_existing_remote_release_branch(project) -> None:
    root = project("python")
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    assert (
        call(root, "git", "update-ref", "refs/remotes/origin/release/v0.1.0", "develop").returncode
        == 0
    )

    result = call(root, ".agents/bin/agent-release", "prepare")

    assert result.returncode != 0
    assert "already exists" in result.stdout


def test_prepare_refuses_a_missing_master(project) -> None:
    root = project("python")
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    assert call(root, "git", "update-ref", "-d", "refs/heads/master").returncode == 0

    result = call(root, ".agents/bin/agent-release", "prepare")

    assert result.returncode != 0
    assert "cannot resolve master" in result.stdout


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


def test_gate_rejects_a_fork_pull_request(project) -> None:
    root = project("python")
    violations = gate.validate_event(root, event(root, "feat/x", "", head_repo="someone/demo"))
    assert any("same repository" in item for item in violations)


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


def test_gate_rejects_a_hotfix_still_at_the_initial_version(project) -> None:
    root = project("python")
    tree = call(root, "git", "rev-parse", "master^{tree}").stdout.strip()
    master = call(root, "git", "rev-parse", "master").stdout.strip()
    head = call(root, "git", "commit-tree", tree, "-p", master, "-m", "hotfix").stdout.strip()
    call(root, "git", "branch", "-f", "pr-head", head)
    body = "Hotfix-Validation-Tradeoff: lint only"

    violations = gate.validate_event(root, event(root, "hotfix/v0.1.0", body))

    assert any("strictly greater" in item for item in violations)


def test_gate_rejects_equal_version_once_master_has_history(project) -> None:
    root = project("python")
    assert call(root, "git", "switch", "-q", "develop").returncode == 0
    source = call(root, "git", "rev-parse", "develop").stdout.strip()
    master_tree = call(root, "git", "rev-parse", "master^{tree}").stdout.strip()
    child_of_master(root, master_tree)
    develop_tree = call(root, "git", "rev-parse", "develop^{tree}").stdout.strip()
    head = call(
        root, "git", "commit-tree", develop_tree, "-p", source, "-m", "release"
    ).stdout.strip()
    call(root, "git", "branch", "-f", "pr-head", head)

    violations = gate.validate_event(
        root, event(root, "release/v0.1.0", f"Develop-Source-SHA: {source}")
    )

    assert any("strictly greater" in item for item in violations)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("", "Develop-Source-SHA"),
        ("Develop-Source-SHA: abc", "Develop-Source-SHA"),
        ("Develop-Source-SHA: " + "0" * 40, "not a commit"),
    ],
)
def test_gate_rejects_a_missing_or_invalid_develop_source(project, body, expected) -> None:
    root = project("python")
    source, _ = prepare_release(root, "0.2.0")
    call(root, "git", "branch", "-f", "pr-head", "release/v0.2.0")

    violations = gate.validate_event(root, event(root, "release/v0.2.0", body))

    assert any(expected in item for item in violations)


def test_gate_rejects_a_head_that_is_not_the_source_child(project) -> None:
    root = project("python")
    source, _ = prepare_release(root, "0.2.0")
    tree = call(root, "git", "rev-parse", "release/v0.2.0^{tree}").stdout.strip()
    master = call(root, "git", "rev-parse", "master").stdout.strip()
    head = call(root, "git", "commit-tree", tree, "-p", source, "-p", master, "-m", "two")
    call(root, "git", "branch", "-f", "pr-head", head.stdout.strip())

    violations = gate.validate_event(
        root, event(root, "release/v0.2.0", f"Develop-Source-SHA: {source}")
    )

    assert any("only parent" in item for item in violations)


def test_gate_rejects_a_source_not_reachable_from_develop(project) -> None:
    root = project("python")
    source, _ = prepare_release(root, "0.2.0")
    tree = call(root, "git", "rev-parse", "release/v0.2.0^{tree}").stdout.strip()
    master = call(root, "git", "rev-parse", "master").stdout.strip()
    other = call(root, "git", "commit-tree", tree, "-p", master, "-m", "other").stdout.strip()
    head = call(root, "git", "commit-tree", tree, "-p", other, "-m", "head").stdout.strip()
    call(root, "git", "branch", "-f", "pr-head", head)

    violations = gate.validate_event(
        root, event(root, "release/v0.2.0", f"Develop-Source-SHA: {other}")
    )

    assert any("not reachable from develop" in item for item in violations)
    assert not any("not a commit" in item for item in violations)


def test_projection_rejects_changes_and_unlisted_deletions() -> None:
    source = {
        "a.py": ("100644", "blob", "1"),
        "b.py": ("100644", "blob", "2"),
        "AGENTS.md": ("100644", "blob", "3"),
    }
    release = {"a.py": ("100755", "blob", "1")}
    violations = gate.validate_projection(source, release)
    assert any("changes a path" in item for item in violations)
    assert any("deletes a path outside" in item for item in violations)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("docs/design.md", True),
        ("docs/changelog/v0.2.0.md", False),
        ("docs/changelog-old/x.md", True),
        ("docs/Changelog/a.md", False),
        ("AGENTS.md", True),
        ("Agents.md", True),
        (".agents/skills/x", True),
        (".Agents/x", True),
        ("README.md", False),
    ],
)
def test_development_only_paths(path: str, expected: bool) -> None:
    assert gate.is_development_only_path(path) == expected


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
        (
            "release/v0.2.0",
            {"pyproject.toml": '[project]\nversion = "0.2.0"\n'},
            {},
            False,
            "manifest",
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


def test_the_workflow_commands_reach_a_verdict(project, tmp_path: Path) -> None:
    root = project("python")
    source, _ = prepare_release(root, "0.2.0")
    call(root, "git", "branch", "-f", "pr-head", "release/v0.2.0")
    head = call(root, "git", "rev-parse", "pr-head").stdout.strip()
    remote = tmp_path / "origin.git"
    assert call(tmp_path, "git", "init", "-q", "--bare", str(remote)).returncode == 0
    push = call(
        root,
        "git",
        "push",
        "-q",
        str(remote),
        "develop",
        "master",
        "refs/heads/pr-head:refs/pull/1/head",
    )
    assert push.returncode == 0, push.stdout
    policy = tmp_path / "policy"
    assert call(tmp_path, "git", "init", "-q", "--bare", str(policy)).returncode == 0
    call(policy, "git", "remote", "add", "origin", str(remote))
    assert (
        call(
            policy,
            "git",
            "fetch",
            "-q",
            "--no-tags",
            "origin",
            "+refs/heads/develop:refs/heads/develop",
        ).returncode
        == 0
    )
    script = call(policy, "git", "show", "refs/heads/develop:.github/scripts/run-master-gate.sh")
    assert script.returncode == 0, script.stdout
    runner = tmp_path / "run-master-gate.sh"
    runner.write_text(script.stdout)
    event_path = tmp_path / "event.json"
    event_path.write_text(
        json.dumps(event(root, "release/v0.2.0", f"Develop-Source-SHA: {source}", head_sha=head))
    )

    ok = call(tmp_path, "sh", str(runner), str(policy), str(event_path), "1")

    assert ok.returncode == 0, ok.stdout
    assert "master merge gate: OK" in ok.stdout

    bad = call(root, "git", "rev-parse", "feat/x").stdout.strip()
    assert (
        call(
            root, "git", "push", "-q", str(remote), "refs/heads/feat/x:refs/pull/2/head"
        ).returncode
        == 0
    )
    event_path.write_text(json.dumps(event(root, "feat/x", "", head_sha=bad)))

    rejected = call(tmp_path, "sh", str(runner), str(policy), str(event_path), "2")

    assert rejected.returncode != 0
    assert "master accepts only" in rejected.stdout


def test_tag_creates_the_release_tag_on_origin_master(project) -> None:
    root = project("python")
    master = call(root, "git", "rev-parse", "master").stdout.strip()
    assert call(root, "git", "update-ref", "refs/remotes/origin/master", master).returncode == 0

    result = call(root, ".agents/bin/agent-release", "tag")

    assert result.returncode == 0, result.stdout
    assert call(root, "git", "rev-parse", "release-v0.1.0^{commit}").stdout.strip() == master
    again = call(root, ".agents/bin/agent-release", "tag")
    assert again.returncode != 0
    assert "already exists" in again.stdout


def test_tag_requires_a_fetched_origin_master(project) -> None:
    root = project("python")

    result = call(root, ".agents/bin/agent-release", "tag")

    assert result.returncode != 0
    assert "fetch origin first" in result.stdout


def test_the_project_rules_list_every_forbidden_path() -> None:
    rules = (GATE.parents[2] / "templates/common/AGENTS.md").read_text()
    for name in gate.DEVELOPMENT_ONLY_ROOTS:
        assert f"`{name}/`" in rules
    for name in gate.DEVELOPMENT_ONLY_FILES:
        assert f"`{name}`" in rules
    assert "`docs/changelog/`" in rules
