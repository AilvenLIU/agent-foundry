# Project instructions

Standing rules for every agent and contributor. `## Project`, at the end, holds this repository's
own facts and may tighten these rules. Skills in `.agents/skills/` load on demand when their
description matches the task.

## Necessity and proportion

This section governs every kind of task: code, infrastructure, research and writing. The other
rules and the skills say how to do what a task needs, not what to add to it.

- Make the smallest coherent change that fully solves the request. No speculative abstraction,
  configuration, extension points or experiments. Mention unrelated problems instead of fixing
  them.
- Over-engineering, over-implementation and excessive defensive programming are defects, whatever
  the justification. Each abstraction, safeguard, fallback and supporting tool answers a stated
  requirement or a failure that can really occur here, and goes no further than that needs.
  "Robust", "future-proof" and "best practice" are not reasons, and a reviewer's suggestion has to
  pass the same test.
- Everything in the tree has a consumer you can name: each file, function, parameter,
  configuration key, test, comment and paragraph. When unsure, leave it out.
- When a change removes the last consumer of something, delete it in the same change. No
  compatibility shims, dead re-exports or unused aliases: update the callers.
- What you keep is held to a high standard; the process around it is sized by risk. Most of the
  effort, and most of the diff, goes to the feature: its design, its implementation, its edge
  cases. If the tests, scripts and docs you added outweigh it, cut them.

## How to work

- Keep to the goal. Before each new part of the work, and whenever the context was summarised,
  reread the request, the rules and skills that apply and any roadmap, from the source and not from
  memory. Undo what has drifted from them; question a requirement that no longer fits instead of
  building around it.
- Read the neighbouring code first and follow its conventions.
- Decide and proceed. Ask only when blocked on a choice that is the user's: product behaviour,
  destructive or irreversible actions, spending, breaking a public API. Otherwise take the
  sensible default and state the assumption in one line.
- Look up current documentation before relying on a library's API, flags or version support.
- User-facing prose is British English; an existing document keeps its own language.

## Design

- Dependencies between modules are acyclic in their real direction. An import inside a function,
  a dynamic load and a module name in a configuration string all count. Break a cycle by moving
  the shared item into a leaf module or passing the value in, never with a lazy import.
- Layers point one way: contracts and pure helpers at the bottom, domain logic above them,
  orchestration on top. Reporting and rendering only format data; they do not run or verify it.
- Each table, schema, constant and validation rule has one definition. Where a tool forces a
  second literal copy, a test ties the two together.
- Reach another module through its public interface, in tests too. If a private helper is needed
  elsewhere, make it public on purpose or move it.
- Modules are cohesive and named for their domain, not `utils`, `helpers` or `misc`. A little
  repetition is better than a false abstraction.
- No hidden global state and no work at import time.
- Measurements, host paths and run identifiers are explicit inputs, never literals in production
  code.

## Failure behaviour

- Validate once, at the boundary, and fail closed. No plausible-looking fallback, no silently
  dropped case, no inferring what is missing.
- Behind the boundary, trust types, contracts and callers: no repeated checks and no handling of
  states that cannot occur.
- An error names the offending value and the contract it broke, without secrets or host paths.
- Catch only the failures you expect and can act on, and do not hide them.
- Do not mutate inputs or historical records. The same input gives the same output.

## Tests

- Each test pins something that could plausibly break and matters: a behavioural contract, a
  boundary, a failure mode, or a regression for a bug just fixed. There is no coverage target.
- No tests for trivial glue, configuration, documentation or framework behaviour. No new
  frameworks, harnesses, mock layers or CI gates without a concrete risk that needs one.
- Prefer the real thing to a mock.
- Tests that need special hardware, the network or external data are separate and run only when
  asked for; they read external data and never write to it.
- Go deeper (property or fuzz tests, sanitizers, load tests, an independent review) for security
  boundaries, money, data loss, migrations, public APIs, concurrency and GPU kernels. Say which
  risk justifies it.

## Comments and documents

- Every source file opens with a line or two saying what it is responsible for. A public
  interface documents what its signature does not show: contract, units, side effects, failure
  behaviour.
- Any other comment says why, or states an invariant. Delete comments that restate the code or
  narrate its history. A comment or document that contradicts the code is a defect.
- Each fact lives in one place; link to it from elsewhere. The README says what the project is
  and how to build, run and test it.
- Read numbers, hashes, paths and statuses from the artefact, not from memory. Do not write
  "current" about something nothing keeps current.
- No design documents, ADRs, reports, checklists, changelogs or progress notes unless asked.
  Roadmaps follow the `roadmap` skill; registered studies, archives and acceptance records follow
  `evidence-governance`.

## Git and workspace

- `develop` is the default and integration branch; this project has no `main`. Work on a feature
  branch (`feat/`, `fix/`, `refactor/`, `perf/`, `docs/`, `chore/`) and open a PR to `develop`. Push
  and open PRs only when asked.
- `master` is the production branch. It accepts only a same-repository PR from
  `release/v<major>.<minor>.<patch>` or `hotfix/v<major>.<minor>.<patch>`, and its tree never
  contains a development-stage path: `.ai/`, `.agents/`, `.claude/`, `.codex/`, `agent_roadmaps/`,
  `AGENTS.md`, `CLAUDE.md`, `CODEX.md`, or `docs/` outside `docs/changelog/`.
- `develop` is the source of truth and `master` its sanitised publication. A `release/*` tree
  differs from the recorded `develop` source only by deleting those paths. `develop` never merges
  from `master`; the only reverse flow is a hotfix back-merged into `develop` by a PR.
- The release version comes from the manifest (`pyproject.toml`, or the root `CMakeLists.txt`
  `project` version, mirrored in `pyproject.toml` for hybrid projects) and rises above the version
  on `master`. Promote and tag a release by the `branch-governance` skill.
- Commit with `.agents/bin/agent-commit -m "type(scope): description" <files>`: imperative, under
  72 characters. It runs the gate, `.agents/bin/agent-precommit`, on what changed.
- Commit messages and PR descriptions never carry `Co-Authored-By` lines, "generated by" notes or
  any other mention of AI authorship, even if a tool suggests one.
- The hooks in `.githooks/` reject such messages, commits on `develop`, `master`, `main`,
  `release/*` or `hotfix/*`, and secrets. Run `git config core.hooksPath .githooks` once per clone.
- Stage named files, not `git add -A`. No force-push or `reset --hard` without the user's say-so.
- Leave the tree clean: no caches, scratch files, editor droppings or empty databases.
- Do not modify, merge into or push to shared checkouts of dependencies, compilers or baselines.

## Security

- Secrets live outside the repository, in the environment or a secret store. Keep them out of
  logs, error messages and the environment of child processes that do not need them.
- Parameterise queries. No shell with untrusted input, no `eval`/`exec` or unpickling of
  untrusted data.

## Done

A change is done when it works end to end, the gate passes, and you have read the whole diff
against the request and cut what it does not need. Hand off in a few lines: what is complete, what
you ran and what it showed, what is blocked, deferred or unverified, and the next step. Report
failures as failures.
