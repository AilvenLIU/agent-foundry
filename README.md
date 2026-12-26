# Agent Foundry

Standing instructions, skills and project scaffolds for coding agents working on Python, C++/CUDA
and hybrid projects. Everything is plain `AGENTS.md` and `.agents/skills/`, so Claude Code, Codex,
Cursor and other readers of those files share one source.

Current models already know how to build, test, navigate and look things up. The foundry therefore
holds only what they cannot know: the owner's decisions, the pitfalls that models really hit, and
four small tools.

## Create a project

```bash
python3 .agents/skills/create-project/scripts/init.py /path/to/project --type python
```

`--type` is `python`, `cpp` or `hybrid` (Python over a native core, bound with nanobind);
`--no-cuda` makes the native types CPU-only. To update a project generated earlier, follow
[the create-project skill](.agents/skills/create-project/SKILL.md).

## What a project gets

- `AGENTS.md`: necessity and proportion, design, failure behaviour, tests, documents, git, security
  and the definition of done, plus a short part for each language. `CLAUDE.md` only imports it.
- A scaffold that builds, with the formatter, linter and type checker already configured.
- `.agents/bin/agent-precommit`, the gate: format, lint, type-check, build and test what changed.
  `agent-commit` runs it and commits the named files.
- `.agents/bin/agent-roadmap`: phases and tasks in dependency order, for work that spans sessions.
- `.agents/bin/agent-release`: runs after a version bump on `develop` and creates the sanitised
  `release/v<x.y.z>` branch; its `tag` command tags the merged `master` commit once it is deployed.
- `.github/workflows/master-merge-gate.yml`: checks every PR to `master` for its source branch,
  tree, version and deletion-only release projection.
- `.githooks/`: rejects commits on `develop`, `master`, `release/*`, `hotfix/*` or `main`, staged
  secrets and AI attribution, whichever agent or person commits.
- The skills below, linked into `.claude/skills/` for Claude Code.

| Skill | Holds |
|-------|-------|
| `roadmap` | Planning and handing over work that spans sessions |
| `branch-governance` | Promoting a release from `develop` to `master`, hotfixes, hosted branch rules |
| `service-cicd`, `deploy-service` | Decisions on CI/CD, artefact storage, runners and host deployment |
| `evidence-governance` | Rules for studies, benchmarks, archives and acceptance reviews |
| `self-evolving-systems` | Designing experience-based evolution, governed change, evidence gates and automatic modes |
| `cuda` | Error, memory, numerics and test pitfalls (projects with CUDA) |
| `python-bindings` | The nanobind boundary and wheels (hybrid projects) |
| `python-env` | Repairing pyenv and Poetry (projects with Python) |
| `create-project` | Generating and updating projects (this repository only) |

## Tests

`python3 -m pytest` needs pytest, PyYAML, ruff and mypy. The native test is skipped without CMake,
Ninja, a C++ compiler, clang-format and clang-tidy.

## Licence

CC BY-NC-SA 4.0, see `LICENSE`. Generated projects do not inherit it.
