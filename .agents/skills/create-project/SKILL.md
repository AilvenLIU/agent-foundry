---
name: create-project
description: Generate a new Python, C++/CUDA or hybrid project from Agent Foundry, or bring an existing project's agent tooling up to date with it. Use only inside the Agent Foundry repository.
---

# Create or update a project

## New project

```bash
python3 .agents/skills/create-project/scripts/init.py <dir> --type python|cpp|hybrid [--no-cuda]
```

The directory name becomes the project name. The result has `AGENTS.md`, the agent tooling, a
scaffold that builds, and two branches: `develop` (the default, checked out) with every file, and
`master`, an initial commit whose tree holds only the production files. Fill in `## Project` in
its `AGENTS.md` with what an agent cannot learn from the code.

## Existing project

`sync.py` does a three-way merge per file, so it keeps what the project customised.

1. Generate a reference of the same type in a scratch directory, with `--no-cuda` if the project has
   no CUDA.
2. On a new branch in the project, with a clean tree, run
   `python3 .agents/skills/create-project/scripts/sync.py <repo> <reference>`.
3. Work through the report:
   - `CONFLICT`: take the template where it already has the project's fix, otherwise keep the
     project's behaviour.
   - `kept (customised, template dropped it)`: the template no longer uses this file. Move behaviour
     the project still needs into its own scripts, then delete it. `.agents/project.yml` always goes.
   - `kept (repo-owned)`: the project's own skills and records. Leave them.
4. Rebuild `AGENTS.md` from the reference and carry over the project's `## Project` section and any
   rule it tightened. Take over `CLAUDE.md`. Compare `.gitignore`, `.clang-format`, `.clang-tidy` and
   the tool settings in `pyproject.toml`; the project's own choices win.
5. Search the project for references to removed commands and files, such as `agent-init`,
   `agent-build` and `.agents/constraints`, and update them.
6. Check: `git config core.hooksPath` is `.githooks`, `agent-roadmap validate` passes if there is a
   roadmap, and `agent-precommit` passes on a real change.
7. To adopt the `develop`/`master` branch model, follow the `branch-governance` skill. Its first
   release projection removes the development-stage paths still on the old default branch.
