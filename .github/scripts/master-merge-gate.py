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
    """Return whether `path` is a development-stage path forbidden on `master`, ignoring case."""
    lowered = path.lower()
    if lowered in {name.lower() for name in DEVELOPMENT_ONLY_FILES}:
        return True
    if any(lowered == root or lowered.startswith(f"{root}/") for root in DEVELOPMENT_ONLY_ROOTS):
        return True
    if lowered == "docs" or lowered.startswith("docs/"):
        return not (lowered == CHANGELOG_DIR or lowered.startswith(f"{CHANGELOG_DIR}/"))
    return False


def branch_version(branch: str) -> tuple[int, int, int] | None:
    """Return the version a `release/vX.Y.Z` or `hotfix/vX.Y.Z` name declares."""
    match = RELEASE_BRANCH.fullmatch(branch)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def parse_pyproject_version(text: str) -> str | None:
    """Return `[project].version`, else `[tool.poetry].version`, from pyproject text."""
    section = ""
    fallback: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        match = re.fullmatch(r"""version\s*=\s*(["'])(.*?)\1\s*(?:#.*)?""", line)
        if match is not None and section == "project":
            return match.group(2)
        if match is not None and section == "tool.poetry" and fallback is None:
            fallback = match.group(2)
    return fallback


def parse_cmake_version(text: str) -> str | None:
    """Return the version argument of the root `project(...)` call in CMake text."""
    call = PROJECT_CALL.search(text)
    match = CMAKE_VERSION.search(call.group(1)) if call is not None else None
    return None if match is None else match.group(1)


def read_version(manifests: Mapping[str, str]) -> tuple[str | None, str | None, list[str]]:
    """Return the authoritative version, its manifest path and any mirror violations.

    A root `CMakeLists.txt` owns the version (cpp and hybrid); otherwise `pyproject.toml` does.
    A hybrid `pyproject.toml` must mirror the CMake version exactly.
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
                    f"{PYPROJECT_MANIFEST} version {mirrored} must equal {CMAKE_MANIFEST} "
                    f"version {version}"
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

    `allow_equal` holds only while `master` is still the generator's initial commit.
    """
    declared = branch_version(head_ref)
    if declared is None:
        return []
    version, path, violations = read_version(head_manifests)
    if version is None or path is None:
        return violations
    if STRICT_VERSION.fullmatch(version) is None:
        violations.append(
            f"{path} version must be <major>.<minor>.<patch> with no suffix: {version}"
        )
        return violations
    if version != ".".join(str(part) for part in declared):
        violations.append(
            f"branch name declares {'.'.join(map(str, declared))} but {path} declares {version}"
        )
        return violations
    master_version, master_path, master_violations = read_version(master_manifests)
    violations.extend(master_violations)
    if master_path is None:
        return violations
    if master_version is None or STRICT_VERSION.fullmatch(master_version) is None:
        violations.append(
            f"{master_path} on {MASTER_BRANCH} must declare a strict semantic version"
        )
        return violations
    current = tuple(int(part) for part in master_version.split("."))
    if declared < current or (declared == current and not allow_equal):
        violations.append(
            f"version {version} must be strictly greater than {MASTER_BRANCH} "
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
            violations.append(f"release tree deletes a path outside the allowlist: {path}")
    return violations


def body_fields(body: str, label: str) -> list[str]:
    """Return the value of every `Label: value` line in a pull-request body."""
    prefix = f"{label.lower()}:"
    return [
        line.strip()[len(prefix) :].strip()
        for line in body.splitlines()
        if line.strip().lower().startswith(prefix)
    ]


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
    entries: dict[str, TreeEntry] = {}
    for record in run_git(repo, "ls-tree", "-r", "-z", rev).split("\0"):
        if record:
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


def tag_violation(repo: Path, version: str) -> list[str]:
    """Return a violation when the release tag for `version` already exists."""
    tag = f"release-v{version}"
    if resolve(repo, f"refs/tags/{tag}") is None:
        return []
    return [f"tag {tag} already exists; a released version cannot be reused"]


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
    head_repo = (head.get("repo") or {}).get("full_name")
    base_repo = (base.get("repo") or {}).get("full_name")
    if head_repo is None or base_repo is None or head_repo != base_repo:
        violations.append("master accepts pull requests only from branches of the same repository")
    declared = branch_version(head_ref)
    if declared is None:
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
            allow_equal=head_ref.startswith("release/") and not parents(repo, master_sha),
        )
    )
    violations.extend(tag_violation(repo, ".".join(map(str, declared))))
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
    source_manifests = manifests_of(repo, source_tree)
    version, path, violations = read_version(source_manifests)
    if version is None or path is None:
        return violations
    if STRICT_VERSION.fullmatch(version) is None:
        return [f"{path} version must be <major>.<minor>.<patch> with no suffix: {version}"]
    target = f"release/v{version}"
    if resolve(repo, f"refs/heads/{target}") or resolve(repo, f"refs/remotes/origin/{target}"):
        return [f"branch {target} already exists; fetch origin and choose a new version"]
    violations.extend(tag_violation(repo, version))
    if master_ref:
        master = resolve(repo, master_ref)
    else:
        master = resolve(repo, f"refs/remotes/origin/{MASTER_BRANCH}") or resolve(
            repo, f"refs/heads/{MASTER_BRANCH}"
        )
    if master is None:
        hint = (
            f"cannot resolve --master-ref {master_ref}"
            if master_ref
            else f"cannot resolve origin/{MASTER_BRANCH}; fetch origin first"
        )
        return [*violations, hint]
    violations.extend(
        validate_version(
            target,
            source_manifests,
            manifests_of(repo, tree_entries(repo, master)),
            allow_equal=not parents(repo, master),
        )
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


def tag_release(repo: Path, commit_ref: str | None) -> list[str]:
    """Create `release-v<x.y.z>` on a merged `master` commit, once."""
    master = resolve(repo, f"refs/remotes/origin/{MASTER_BRANCH}")
    if master is None:
        return [f"cannot resolve origin/{MASTER_BRANCH}; fetch origin first"]
    if run_git(repo, "rev-parse", "--is-shallow-repository").strip() == "true":
        return ["this is a shallow clone; fetch the full history before tagging"]
    target = master if commit_ref is None else resolve(repo, commit_ref)
    if target is None:
        return [f"cannot resolve commit {commit_ref}"]
    if target not in run_git(repo, "rev-list", "--first-parent", master).split():
        return [f"commit {target} is not on the first-parent line of origin/{MASTER_BRANCH}"]
    if not parents(repo, target):
        return [
            f"commit {target} is the generator's initial commit; "
            "merge the release pull request before tagging"
        ]
    version, path, violations = read_version(manifests_of(repo, tree_entries(repo, target)))
    if violations:
        return violations
    if version is None or path is None:
        return [f"no version in {PYPROJECT_MANIFEST} or {CMAKE_MANIFEST}"]
    if STRICT_VERSION.fullmatch(version) is None:
        return [f"{path} version must be <major>.<minor>.<patch> with no suffix: {version}"]
    tag = f"release-v{version}"
    existing = resolve(repo, f"refs/tags/{tag}")
    if existing == target:
        print(f"tag:  {tag} already exists at {target}")
        return []
    if existing is not None:
        return [f"tag {tag} already exists at {existing}; a released version cannot be reused"]
    run_git(repo, "update-ref", f"refs/tags/{tag}", target, "0" * 40)
    print(f"tag:  {tag} -> {target}")
    print(f"push: git push origin refs/tags/{tag}")
    return []


def main(argv: list[str] | None = None) -> int:
    """Run the gate, the release builder or the tag command."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    gate = commands.add_parser("gate", help="validate a master-bound pull-request event")
    gate.add_argument("--event-path", required=True, type=Path)
    build = commands.add_parser("prepare", help="create release/v<x.y.z> from a develop commit")
    build.add_argument("--source", default=DEVELOP_BRANCH)
    build.add_argument("--master-ref", default=None)
    tag = commands.add_parser("tag", help="tag a merged master commit")
    tag.add_argument("--commit", default=None)
    for command in commands.choices.values():
        command.add_argument("--repo", default=".", type=Path)
    args = parser.parse_args(argv)
    if args.command == "gate":
        violations = validate_event(args.repo.resolve(), json.loads(args.event_path.read_text()))
        label = "master merge gate"
    elif args.command == "tag":
        violations = tag_release(args.repo.resolve(), args.commit)
        label = "agent-release tag"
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
