#!/usr/bin/env python3
"""Generate a new project from Agent Foundry.

AGENTS.md and .gitignore are the common part followed by one fragment per language. The scaffold
comes from templates/<fragment>/files/ and the agent tooling from this repository.
"""

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FOUNDRY = Path(__file__).resolve().parents[4]
TEMPLATES = FOUNDRY / "templates"
TOOLING = (".agents", ".claude", ".githooks")
# The gate files copied from `.github`; sync.py uses the same list.
GATE_FILES = (
    ".github/scripts/master-merge-gate.py",
    ".github/scripts/run-master-gate.sh",
    ".github/workflows/master-merge-gate.yml",
)

FRAGMENTS = {
    "python": ("python",),
    "cpp": ("cpp", "cuda"),
    "hybrid": ("cpp", "cuda", "python", "hybrid"),
}
# Whose files/ directory is copied; a later one overrides an earlier one.
SCAFFOLDS = {"python": ("python",), "cpp": ("cpp",), "hybrid": ("cpp", "hybrid")}
# Skills only some projects need; every other skill goes to all of them.
SKILL_FRAGMENTS = {"cuda": "cuda", "python-bindings": "hybrid", "python-env": "python"}
FOUNDRY_ONLY_SKILLS = {"create-project"}


def compose(name: str, fragments: tuple[str, ...]) -> str:
    """Join the common and per-fragment versions of one template file."""
    parts = [TEMPLATES / part / name for part in ("common", *fragments)]
    return "\n".join(part.read_text() for part in parts if part.exists())


def skipped_skills(fragments: tuple[str, ...]) -> set[str]:
    unused = {skill for skill, needs in SKILL_FRAGMENTS.items() if needs not in fragments}
    return FOUNDRY_ONLY_SKILLS | unused


def source_files(directory: Path) -> list[Path]:
    """List the files below `directory` that git does not ignore: no caches, no local settings."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", directory]
    listing = subprocess.run(command, cwd=FOUNDRY, capture_output=True, text=True, check=True)
    files = {FOUNDRY / name for name in listing.stdout.split("\0")[:-1]}
    return sorted(file for file in files if file.is_symlink() or file.is_file())


def copy_tooling(target: Path, fragments: tuple[str, ...]) -> None:
    skills = skipped_skills(fragments)
    paths = [*TOOLING, *GATE_FILES]
    for file in (file for name in paths for file in source_files(FOUNDRY / name)):
        path = file.relative_to(FOUNDRY)
        if path.parts[1] == "skills" and path.parts[2] in skills:
            continue
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, target / path, follow_symlinks=False)


def copy_scaffold(target: Path, kind: str, values: dict[str, str]) -> None:
    def fill(text: str) -> str:
        for token, value in values.items():
            text = text.replace(token, value)
        return text

    for part in SCAFFOLDS[kind]:
        source = TEMPLATES / part / "files"
        for file in source_files(source):
            destination = target / fill(str(file.relative_to(source)).removesuffix(".in"))
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(fill(file.read_text()))


def load_gate():
    """Load the merge-gate script so the forbidden-path predicate has one implementation."""
    gate_path = FOUNDRY / ".github/scripts/master-merge-gate.py"
    spec = importlib.util.spec_from_file_location("master_merge_gate", gate_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {gate_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def commit_branches(target: Path) -> None:
    """Commit the production tree on `master`, then the full tree on `develop`.

    Two phases keep development-stage paths off `master` while `develop` descends from it, so a
    release PR shares history with `master`. Hooks are configured after both commits because they
    refuse commits on either branch.
    """
    gate = load_gate()
    listing = subprocess.run(
        ["git", "ls-files", "-s", "-z"],
        cwd=target,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    entries = []
    for record in listing.split("\0"):
        if not record:
            continue
        info, path = record.split("\t", 1)
        mode, blob, _stage = info.split()
        if not gate.is_development_only_path(path):
            entries.append(f"{mode} {blob}\t{path}\0")
    with tempfile.TemporaryDirectory() as scratch:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
        subprocess.run(
            ["git", "update-index", "-z", "--index-info"],
            cwd=target,
            input="".join(entries),
            text=True,
            env=env,
            check=True,
        )
        tree = subprocess.run(
            ["git", "write-tree"], cwd=target, capture_output=True, text=True, env=env, check=True
        ).stdout.strip()
    master = subprocess.run(
        ["git", "commit-tree", tree, "-m", "chore: initialise project from agent-foundry"],
        cwd=target,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    for args in (
        ("update-ref", "refs/heads/master", master),
        ("update-ref", "refs/heads/develop", master),
        ("symbolic-ref", "HEAD", "refs/heads/develop"),
        ("commit", "-q", "-m", "chore: add agent tooling scaffolding"),
        ("config", "core.hooksPath", ".githooks"),
    ):
        subprocess.run(["git", *args], cwd=target, check=True)


def create_project(target: Path, kind: str, *, cuda: bool = True) -> None:
    """Write a project of `kind` into `target`, which must be absent or empty, and commit it.

    The directory name becomes the project name. Raises ValueError for an unusable name and
    FileExistsError for a directory with content.
    """
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", target.name):
        raise ValueError(f"'{target.name}' is not usable as a project name")
    if target.exists() and any(target.iterdir()):
        raise FileExistsError(f"{target} is not empty")
    fragments = tuple(part for part in FRAGMENTS[kind] if cuda or part != "cuda")
    values = {
        "@PROJECT@": target.name,
        "@PACKAGE@": target.name.lower().replace("-", "_"),
        "@LANGUAGES@": "CXX CUDA" if "cuda" in fragments else "CXX",
    }

    target.mkdir(parents=True, exist_ok=True)
    copy_tooling(target, fragments)
    copy_scaffold(target, kind, values)
    (target / ".gitignore").write_text(compose("gitignore", fragments))
    (target / "AGENTS.md").write_text(compose("AGENTS.md", fragments) + "\n## Project\n")
    (target / "CLAUDE.md").write_text(compose("CLAUDE.md", fragments))
    (target / "README.md").write_text(f"# {target.name}\n")

    for args in (("init", "-q", "-b", "master"), ("add", ".")):
        subprocess.run(["git", *args], cwd=target, check=True)
    commit_branches(target)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a new project from Agent Foundry.")
    parser.add_argument("target", type=Path, help="new directory; its name is the project name")
    parser.add_argument("--type", choices=FRAGMENTS, required=True, dest="kind")
    parser.add_argument("--no-cuda", action="store_true", help="CPU-only native code")
    args = parser.parse_args()
    target = args.target.resolve()
    try:
        create_project(target, args.kind, cuda=not args.no_cuda)
    except (ValueError, FileExistsError) as error:
        sys.exit(f"error: {error}")
    except subprocess.CalledProcessError as error:
        sys.exit(f"error: the files are written, but `{' '.join(error.cmd)}` failed")
    print(f"Created {target}, committed on develop.")
    if args.kind != "cpp":
        # Poetry prefers an activated environment to the project's own, and would install into it.
        install = (
            "env -u VIRTUAL_ENV poetry install" if "VIRTUAL_ENV" in os.environ else "poetry install"
        )
        print(f"Next: `{install}`, then commit poetry.lock on a feature branch.")


if __name__ == "__main__":
    main()
