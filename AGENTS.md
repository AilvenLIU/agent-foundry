# Agent Foundry

Vendor-neutral instructions, skills and scaffolds for coding agents; see `README.md` for what they
are and how to generate a project. Everything here is copied into other projects, so judge a change
by what it does there. The rules in `templates/common/AGENTS.md` apply here too: read them first.

## Layout

- `templates/<common|python|cpp|cuda|hybrid>/`: `AGENTS.md` and `gitignore` fragments that the
  generator joins, and `files/`, the scaffold. `@PROJECT@`, `@PACKAGE@` and `@LANGUAGES@` are filled
  in, and the suffix `.in`, which hides a file from tools here, is dropped.
- `.agents/skills/<name>/SKILL.md`: the skills. `.claude/skills/<name>` is a symlink to each.
- `.agents/bin/`: the gate, the commit wrapper, the release builder and the roadmap tool.
- `.githooks/`: enable with `git config core.hooksPath .githooks`.
- `.github/`: the `master` merge gate workflow and its script, copied into generated projects.

## Editing the instructions

- Write down only the owner's decisions and pitfalls that models actually hit. If a capable model
  would do it anyway, or its harness does it, leave it out; look again when models improve.
- Each rule is one sentence in one place: `templates/common/AGENTS.md` if it always applies, a
  language fragment if it depends on the language, a skill if it is needed only sometimes.
- Prefer a mechanism to prose: tool configuration, a git hook, a CMake target boundary. Do not add
  scripts that check wording, session gates, coverage targets or report formats.
- The roadmap (phases, dependencies, a short handoff) stays, because it carries intent between
  sessions.
- Commits never carry `Co-Authored-By` or any AI attribution. The binding library is nanobind; a
  fork keeps its upstream's.
- User-facing text is British English.
- Work on a feature branch and open a PR to `master`.
- The `develop`/`master` branch model in `templates/common/AGENTS.md` applies to generated
  projects, not to this template repository.

Run `python3 -m pytest` and `ruff check .` after a change to the tools, the templates or the
generator.
