---
name: branch-governance
description: Promote reviewed work from develop to master, cut a release or hotfix branch, or set up branch protection. Use when releasing, when a pull request targets master, or when changing branch or merge-gate rules.
---

# Branch Governance

`develop` is the default and integration branch; `master` is production. The invariants live in
`AGENTS.md`; this skill holds the promotion procedure, the version and tag rules, and the hosted
settings.

## Branch contract

| Target | Allowed source |
|---|---|
| `develop` | feature, fix, refactor, perf, docs and chore branches |
| `master` | same-repository `release/v<x.y.z>`, `hotfix/v<x.y.z>` |

## Versions and tags

- The version is read from the authoritative manifest at the `develop` source commit:
  `pyproject.toml` for Python projects, the root `CMakeLists.txt` `project(... VERSION ...)` for
  C++ and hybrid projects, mirrored in `pyproject.toml` for hybrid. It is `<major>.<minor>.<patch>`
  with no pre-release or build suffix.
- One version names the release branch `release/v<x.y.z>`, a hotfix branch `hotfix/v<x.y.z>` and
  the tag `release-v<x.y.z>`. A branch name other than `release/v<x.y.z>` or `hotfix/v<x.y.z>` is
  refused for `master`.
- A candidate version must be strictly greater than the version on `master`. The only equality is a
  new project's first release: while `master` is still the generator's initial commit, the first
  release may carry the initial version, `release/v0.1.0` tagged `release-v0.1.0`.
- A released version is never reused, even after its branch or tag was deleted: the candidate must
  rise above the version on `master`, and a release branch or tag that already exists blocks a new
  candidate for the same version.
- The tag is created on the merged `master` commit after every required deployment gate for that
  exact commit has succeeded. Never tag a release branch, and never tag a `master` commit whose
  deployment has not succeeded. Automation creates the tag, not a person.
- The tag is create-only: it is never moved, deleted or re-pointed. A correction takes the next
  version. An operational deployment id such as `master-<timestamp>-<sha>` is not a Git tag.

## Promote a release

1. On `develop`, set the version in the authoritative manifest and merge it by PR, with the change
   it describes.
2. Fetch, then run `.agents/bin/agent-release prepare`. It reads the version at the `develop`
   commit, refuses a version not above `master` or a version whose release branch or tag already
   exists, builds the deletion-only tree in a temporary index, and creates `release/v<x.y.z>` once
   with the `develop` commit as its only parent. It does not switch branches, push or tag.
3. Push the printed commit to the printed ref without force.
4. Open the single release PR, `release/v<x.y.z>` to `master`. Its body carries the printed
   `Develop-Source-SHA: <40-character SHA>` line and the validation evidence run on `develop`.
5. Merge after `master-merge-gate` and the project's validation pass, then deploy. After the
   deployment of that `master` commit succeeds, create the tag once as above. Never hand-edit a
   release tree or recycle a release ref.

## Emergency hotfix

Prefer a fix on `develop` and the release flow. Cut `hotfix/v<x.y.z>` from `master` only when
`develop` has diverged too far to ship safely. The tree has no agent tooling, so reach the branch
through a PR from a working branch after enabling `.githooks`, run every check that remains
available, and put one `Hotfix-Validation-Tradeoff: <checks run and omissions>` line in the PR
body. Do not claim the local gate ran. After the merge, back-merge the functional fix into
`develop` by a PR, using a merge or cherry-pick and never a rebase.

## Hosted settings

Repository files cannot set these; the repository owner does them once in the host settings:

- make `develop` the default branch and require a PR for `develop`, `master`, `release/*` and
  `hotfix/*`;
- block direct pushes, force pushes and deletions on `master`, `release/*` and `hotfix/*`, and let
  the creation of a new `release/*` ref succeed while refusing later updates;
- require `master-merge-gate` and the project's validation check for every PR to `master`.

## Adopt an existing project

1. Sync the tooling and gate files as the `create-project` skill describes, on a PR to `develop`.
2. Create `develop` from the current default branch if there is none, and make it the default.
3. Cut the first `release/v<x.y.z>` from `develop`: merging its PR removes the development-stage
   paths still on `master`.