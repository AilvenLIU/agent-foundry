#!/usr/bin/env python3
"""Master merge gate and release-branch builder.

`gate` checks a pull request whose base is `master`: only a same-repository
`release/v<x.y.z>` or `hotfix/v<x.y.z>` branch may target it, the head tree carries no
development-stage path, the version comes from the manifest and rises above the one on
`master`, and a `release/*` head is a deletion-only projection of the `develop` commit
named in the pull-request body. `prepare` builds that projection as `release/v<x.y.z>`
from a local commit without touching the worktree.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

MASTER_BRANCH = "master"
DEVELOP_BRANCH = "develop"
RELEASE_SOURCE_LABEL = "Develop-Source-SHA"
HOTFIX_TRADEOFF_LABEL = "Hotfix-Validation-Tradeoff"
DEVELOPMENT_ONLY_ROOTS = (".ai", ".agents", ".claude", ".codex", "agent_roadmaps")
DEVELOPMENT_ONLY_FILES = ("AGENTS.md", "CLAUDE.md", "CODEX.md")
CHANGELOG_DIR = "docs/changelog"
CMAKE_MANIFEST = "CMakeLists.txt"
PYPROJECT_MANIFEST = "pyproject.toml"

SEMVER_COMPONENT = r"(?:0|[1-9][0-9]*)"
STRICT_VERSION = re.compile(rf"{SEMVER_COMPONENT}\.{SEMVER_COMPONENT}\.{SEMVER_COMPONENT}")
RELEASE_BRANCH = re.compile(
    rf"^(?:release|hotfix)/v({SEMVER_COMPONENT})\.({SEMVER_COMPONENT})\.({SEMVER_COMPONENT})$"
)
FULL_SHA = re.compile(r"[0-9a-f]{40}")
PROJECT_CALL = re.compile(r"^\s*project\s*\(([^)]*)\)", re.MULTILINE)
CMAKE_VERSION = re.compile(r"\bVERSION\s+(\S+)")
TreeEntry = tuple[str, str, str]


def is_development_only_path(path: str) -> bool:
    """Return whether `path` is a development-stage path forbidden on `master`."""
    if path in DEVELOPMENT_ONLY_FILES:
        return True
    if any(path == root or path.startswith(f"{root}/") for root in DEVELOPMENT_ONLY_ROOTS):
        return True
    if path == "docs" or path.startswith("docs/"):
        return not (path == CHANGELOG_DIR or path.startswith(f"{CHANGELOG_DIR}/"))
    return False


def branch_version(branch: str) -> tuple[int, int, int] | None:
    """Return the version a `release/vX.Y.Z` or `hotfix/vX.Y.Z` name declares."""
    match = RELEASE_BRANCH.fullmatch(branch)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def format_version(version: tuple[int, int, int]) -> str:
    """Return the dotted text of a parsed version."""
    return ".".join(str(part) for part in version)


def parse_pyproject_version(text: str) -> str | None:
    """Return `[project].version`, else `[tool.poetry].version`, from pyproject text."""
    section = ""
    fallback: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        match = re.fullmatch(r'version\s*=\s*"([^"]*)"\s*(?:#.*)?', line)
        if match is None:
            continue
        if section == "project":
            return match.group(1)
        if section == "tool.poetry" and fallback is None:
            fallback = match.group(1)
    return fallback


def parse_cmake_version(text: str) -> str | None:
    """Return the version argument of the root `project(...)` call in CMake text."""
    call = PROJECT_CALL.search(text)
    if call is None:
        return None
    match = CMAKE_VERSION.search(call.group(1))
    return None if match is None else match.group(1)


def read_version(manifests: Mapping[str, str]) -> tuple[str | None, str | None, list[str]]:
    """Return the authoritative version, its manifest path and any mirror violations.

    CMake owns the version when a root `CMakeLists.txt` exists (cpp and hybrid projects);
    otherwise `pyproject.toml` does. A hybrid `pyproject.toml` must mirror the CMake
    version exactly.
    """
    if CMAKE_MANIFEST in manifests:
        version = parse_cmake_version(manifests[CMAKE_MANIFEST])
        if version is None:
            return None, CMAKE_MANIFEST, [f"{CMAKE_MANIFEST} declares no project version"]
        violations = []
        if PYPROJECT_MANIFEST in manifests:
            mirrored = parse_pyproject_version(manifests[PYPROJECT_MANIFEST])
            if mirrored != version:
                violations.append(
                    f"{PYPROJECT_MANIFEST} version {mirrored} must equal the authoritative "
                    f"{CMAKE_MANIFEST} version {version}"
                )
        return version, CMAKE_MANIFEST, violations
    if PYPROJECT_MANIFEST in manifests:
        version = parse_pyproject_version(manifests[PYPROJECT_MANIFEST])
        if version is None:
            return None, PYPROJECT_MANIFEST, [f"{PYPROJECT_MANIFEST} declares no version"]
        return version, PYPROJECT_MANIFEST, []
    return None, None, [f"no {CMAKE_MANIFEST} or {PYPROJECT_MANIFEST} manifest in the tree"]


def validate_version(
    head_ref: str,
    head_manifests: Mapping[str, str],
    master_manifests: Mapping[str, str],
    *,
    allow_equal: bool = False,
) -> list[str]:
    """Return violations of the release version identity for a master-bound PR.

    `allow_equal` holds only while `master` is still the generator's initial commit, so a new
    project's first release carries its initial version.
    """
    declared = branch_version(head_ref)
    if declared is None:
        return []
    version, path, violations = read_version(head_manifests)
    if version is None or path is None:
        return violations
    if STRICT_VERSION.fullmatch(version) is None:
        violations.append(
            f"{path} version must be <major>.<minor>.<patch> without a pre-release or "
            f"build suffix: {version}"
        )
        return violations
    if version != format_version(declared):
        violations.append(
            f"branch name declares version {format_version(declared)} but {path} declares {version}"
        )
        return violations
    master_version, master_path, master_violations = read_version(master_manifests)
    if master_path is None:
        return violations
    violations.extend(master_violations)
    if master_version is None or STRICT_VERSION.fullmatch(master_version) is None:
        violations.append(
            f"{master_path} on {MASTER_BRANCH} must declare a strict semantic version before "
            "comparison"
        )
        return violations
    current = tuple(int(part) for part in master_version.split("."))
    if declared < current or (declared == current and not allow_equal):
        violations.append(
            f"candidate version {version} must be strictly greater than the {MASTER_BRANCH} "
            f"version {master_version}"
        )
    return violations


def validate_projection(
    source: Mapping[str, TreeEntry], release: Mapping[str, TreeEntry]
) -> list[str]:
    """Return violations unless `release` equals `source` minus development-stage paths."""
    violations = []
    for path in sorted(release.keys() - source.keys()):
        violations.append(f"release tree adds a path absent from the develop source: {path}")
    for path in sorted(source.keys() & release.keys()):
        if source[path] != release[path]:
            violations.append(f"release tree changes a path relative to the develop source: {path}")
    for path in sorted(source.keys() - release.keys()):
        if not is_development_only_path(path):
            violations.append(
                f"release tree deletes a path outside the development-stage list: {path}"
            )
    return violations


def body_fields(body: str, label: str) -> list[str]:
    """Return the value of every `Label: value` line in a pull-request body."""
    prefix = f"{label.lower()}:"
    values = []
    for line in body.splitlines():
        if line.strip().lower().startswith(prefix):
            values.append(line.strip()[len(prefix) :].strip())
    return values


def run_git(
    repo: Path, *args: str, input_text: str | None = None, env: Mapping[str, str] | None = None
) -> str:
    """Run one git command in `repo` and return stdout, raising on a non-zero exit."""
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_text,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def resolve(repo: Path, ref: str) -> str | None:
    """Return the commit id `ref` resolves to, or None when it does not exist."""
    result = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--quiet", "--verify", f"{ref}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def is_ancestor(repo: Path, ancestor: str, descendant: str) -> bool:
    """Return whether `ancestor` is reachable from `descendant`."""
    result = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", ancestor, descendant],
        check=False,
    )
    return result.returncode == 0


def parents(repo: Path, commit: str) -> list[str]:
    """Return the parent ids of `commit`."""
    return run_git(repo, "rev-list", "--parents", "-n", "1", commit).split()[1:]


def tree_entries(repo: Path, rev: str) -> dict[str, TreeEntry]:
    """Map every path of the tree at `rev` to its mode, type and object id."""
    listing = run_git(repo, "ls-tree", "-r", "-z", rev)
    entries = {}
    for record in listing.split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, kind, blob = meta.split()
        entries[path] = (mode, kind, blob)
    return entries


def manifests_of(repo: Path, tree: Mapping[str, TreeEntry]) -> dict[str, str]:
    """Return the text of each version manifest present in `tree`."""
    return {
        path: run_git(repo, "cat-file", "-p", tree[path][2])
        for path in (CMAKE_MANIFEST, PYPROJECT_MANIFEST)
        if path in tree
    }


def validate_release_source(
    repo: Path, head_sha: str, head_tree: Mapping[str, TreeEntry], body: str
) -> list[str]:
    """Return violations of the recorded develop source and deletion-only projection."""
    values = body_fields(body, RELEASE_SOURCE_LABEL)
    if len(values) != 1 or FULL_SHA.fullmatch(values[0]) is None:
        return [
            f"the pull-request body must carry one {RELEASE_SOURCE_LABEL}: <40-character SHA> line"
        ]
    source_sha = values[0]
    develop_sha = resolve(repo, f"refs/heads/{DEVELOP_BRANCH}")
    if develop_sha is None:
        return [f"the {DEVELOP_BRANCH} branch is missing from the fetched repository"]
    if resolve(repo, source_sha) is None:
        return [f"{RELEASE_SOURCE_LABEL} {source_sha} is not a commit in the repository"]
    violations = []
    if not is_ancestor(repo, source_sha, develop_sha):
        violations.append(
            f"{RELEASE_SOURCE_LABEL} {source_sha} is not reachable from {DEVELOP_BRANCH}"
        )
    if parents(repo, head_sha) != [source_sha]:
        violations.append(
            "the release commit must have the recorded develop source as its only parent"
        )
    violations.extend(validate_projection(tree_entries(repo, source_sha), head_tree))
    return violations


def validate_event(repo: Path, event: Mapping[str, object]) -> list[str]:
    """Return the policy violations of one pull-request event against fetched refs."""
    pull = event.get("pull_request")
    if not isinstance(pull, dict):
        raise ValueError("event payload is not a pull-request event")
    base = pull.get("base") or {}
    head = pull.get("head") or {}
    if base.get("ref") != MASTER_BRANCH:
        return []
    head_ref = str(head.get("ref", ""))
    violations = []
    if head.get("repo", {}).get("full_name") != base.get("repo", {}).get("full_name"):
        violations.append("master accepts pull requests only from branches of the same repository")
    if branch_version(head_ref) is None:
        violations.append(
            "master accepts only release/v<major>.<minor>.<patch> or "
            "hotfix/v<major>.<minor>.<patch> branches"
        )
        return violations
    head_sha = resolve(repo, "refs/heads/pr-head")
    if head_sha is None or head_sha != head.get("sha"):
        violations.append("the fetched pull-request head does not match the event head SHA")
        return violations
    master_sha = resolve(repo, f"refs/heads/{MASTER_BRANCH}")
    if master_sha is None:
        violations.append(f"the {MASTER_BRANCH} branch is missing from the fetched repository")
        return violations
    head_tree = tree_entries(repo, head_sha)
    for path in sorted(entry for entry in head_tree if is_development_only_path(entry)):
        violations.append(f"development-stage path is forbidden on {MASTER_BRANCH}: {path}")
    violations.extend(
        validate_version(
            head_ref,
            manifests_of(repo, head_tree),
            manifests_of(repo, tree_entries(repo, master_sha)),
            allow_equal=not parents(repo, master_sha),
        )
    )
    tag = f"release-v{format_version(branch_version(head_ref))}"
    if resolve(repo, f"refs/tags/{tag}") is not None:
        violations.append(f"tag {tag} already exists; a released version cannot be reused")
    body = str(pull.get("body") or "")
    if head_ref.startswith("release/"):
        violations.extend(validate_release_source(repo, head_sha, head_tree, body))
    elif head_ref.startswith("hotfix/"):
        values = body_fields(body, HOTFIX_TRADEOFF_LABEL)
        if len(values) != 1 or not values[0]:
            violations.append(
                f"a hotfix pull request must carry one non-empty {HOTFIX_TRADEOFF_LABEL}: line"
            )
    return violations


def prepare(repo: Path, source_ref: str, master_ref: str | None) -> list[str]:
    """Create `release/v<x.y.z>` as a deletion-only projection of the source commit."""
    source_sha = resolve(repo, source_ref)
    if source_sha is None:
        return [f"cannot resolve source ref {source_ref}"]
    source_tree = tree_entries(repo, source_sha)
    version, path, violations = read_version(manifests_of(repo, source_tree))
    if version is None or path is None:
        return violations
    if STRICT_VERSION.fullmatch(version) is None:
        return [f"{path} version must be <major>.<minor>.<patch> without a suffix: {version}"]
    target = f"release/v{version}"
    if resolve(repo, f"refs/heads/{target}") is not None:
        return [f"branch {target} already exists; a release ref is created once"]
    if resolve(repo, f"refs/tags/release-v{version}") is not None:
        return [f"tag release-v{version} already exists; a released version cannot be reused"]
    master = (
        resolve(repo, master_ref)
        if master_ref
        else resolve(repo, f"refs/remotes/origin/{MASTER_BRANCH}")
        or resolve(repo, f"refs/heads/{MASTER_BRANCH}")
    )
    if master is not None:
        master_version, master_path, master_violations = read_version(
            manifests_of(repo, tree_entries(repo, master))
        )
        violations.extend(master_violations)
        if master_version is not None and master_path is not None:
            if STRICT_VERSION.fullmatch(master_version) is None:
                violations.append(
                    f"{master_path} on {MASTER_BRANCH} must declare a strict semantic version"
                )
            else:
                current = tuple(int(p) for p in master_version.split("."))
                initial = not parents(repo, master)
                if branch_version(target) < current or (
                    branch_version(target) == current and not initial
                ):
                    violations.append(
                        f"version {version} must be strictly greater than the {MASTER_BRANCH} "
                        f"version {master_version}"
                    )
    if violations:
        return violations
    index_lines = "".join(
        f"{mode} {blob}\t{entry}\0"
        for entry, (mode, _, blob) in sorted(source_tree.items())
        if not is_development_only_path(entry)
    )
    with tempfile.TemporaryDirectory() as scratch:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
        run_git(repo, "update-index", "-z", "--index-info", input_text=index_lines, env=env)
        tree = run_git(repo, "write-tree", env=env).strip()
    commit = run_git(
        repo, "commit-tree", tree, "-p", source_sha, "-m", f"chore(release): v{version}"
    ).strip()
    run_git(repo, "update-ref", f"refs/heads/{target}", commit, "0" * 40)
    print(f"release branch: {target}")
    print(f"develop source: {source_sha}")
    print(f"push:           git push origin {commit}:refs/heads/{target}")
    print(f"PR body:        {RELEASE_SOURCE_LABEL}: {source_sha}")
    return []


def main(argv: list[str] | None = None) -> int:
    """Run the gate or the release builder."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    gate = commands.add_parser("gate", help="validate a master-bound pull-request event")
    gate.add_argument("--event-path", required=True, type=Path)
    gate.add_argument("--repo", default=".", type=Path)
    build = commands.add_parser("prepare", help="create release/v<x.y.z> from a develop commit")
    build.add_argument("--source", default=DEVELOP_BRANCH)
    build.add_argument("--master-ref", default=None)
    build.add_argument("--repo", default=".", type=Path)
    args = parser.parse_args(argv)
    if args.command == "gate":
        violations = validate_event(args.repo.resolve(), json.loads(args.event_path.read_text()))
        label = "master merge gate"
    else:
        violations = prepare(args.repo.resolve(), args.source, args.master_ref)
        label = "agent-release prepare"
    if violations:
        print(f"{label} FAILED:", file=sys.stderr)
        for item in violations:
            print(f"  - {item}", file=sys.stderr)
        return 1
    if args.command == "gate":
        print(f"{label}: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
