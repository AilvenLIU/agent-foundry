---
name: branch-governance
description: Promote reviewed work from develop to master, cut a release or hotfix branch, or set up branch protection. Use when releasing, when a pull request targets master, or when changing branch or merge-gate rules.
---

# Branch Governance

The branch invariants are in `AGENTS.md`. This skill holds the release-time rules: where the
version comes from and how it rises, the tag rules, the promotion and hotfix procedures, the
hosted settings and how an existing project adopts the model.

## Versions and tags

- The version is read from the authoritative manifest at the `develop` source commit:
  `pyproject.toml` for Python projects, the root `CMakeLists.txt` `project(... VERSION ...)` for
  C++ and hybrid projects, mirrored in `pyproject.toml` for hybrid. It is `<major>.<minor>.<patch>`
  with no pre-release or build suffix.
- One version names the release branch `release/v<x.y.z>`, a hotfix branch `hotfix/v<x.y.z>` and
  the tag `release-v<x.y.z>`.
- A candidate version must be strictly greater than the version on `master`. The only equality is a
  new project's first release: while `master` is still the generator's initial commit, the first
  release may carry the initial version, `release/v0.1.0` tagged `release-v0.1.0`.
- A released version is never reused, even after its branch or tag was deleted: the candidate must
  rise above the version on `master`. `agent-release prepare` refuses a version whose release
  branch (local or fetched remote-tracking) or tag already exists; the gate refuses a version
  whose tag exists; hosted rules refuse updates and deletions of release refs.
- The tag is named `release-v<x.y.z>` and created on the `master` commit only after every required
  deployment gate for that exact commit has succeeded. Never tag a release branch, and never tag a
  `master` commit whose deployment has not succeeded.
- Create it with the `tag` subcommand of `.github/scripts/master-merge-gate.py`, from a
  full-history clone whose `origin/master` and tags are fetched; a shallow clone is refused. A
  deployment job runs it in its checkout of the `master` commit, which carries no `.agents/`,
  naming the deployed commit:
  `python3 .github/scripts/master-merge-gate.py tag --commit <sha> --repo .`. A maintainer runs
  `.agents/bin/agent-release tag` from a checkout of `develop`, optionally with `--commit <sha>`.
  Without `--commit` the commit is the tip of `origin/master`.
  The commit must be on the first-parent history of `origin/master`, must not be the generator's
  initial commit, and its manifest must pass the same version checks as a release.
- The command reads the version from that commit's manifest, creates the local tag only and prints
  a push command; push the printed tag ref without force. A rerun on a commit already carrying the
  tag succeeds without change; a tag on another commit is refused, and a released version is never
  reused.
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
5. Merge after `master-merge-gate` and the project's validation pass, then deploy. The tag rules
   above govern the tag once the deployment of that `master` commit succeeds. Never hand-edit a
   release tree or recycle a release ref.

## Emergency hotfix

Prefer a fix on `develop` and the release flow. Cut `hotfix/v<x.y.z>` from `master` only when
`develop` has diverged too far to ship safely. The hotfix bumps the patch component in its branch's
manifest, and the back-merge carries the version bump with the functional fix. The tree has no
agent tooling, so reach the branch through a PR from a working branch after enabling `.githooks`,
run every check that remains available, and put one
`Hotfix-Validation-Tradeoff: <checks run and omissions>` line in the PR body. Do not claim the
local gate ran. After the merge, carry the fix back to `develop` by a PR from a feature branch
that cherry-picks the fix commit, following the rule in `AGENTS.md`: merging or rebasing carries
the release commit's deletion projection, which would delete the development-stage paths from
`develop`.

## Hosted settings

Repository files cannot set these; the repository owner does them once in GitHub: the default
branch in the repository settings, branch rules in repository rulesets, tag rules in a tag
ruleset, and the event policy in the Actions settings:

- make `develop` the default branch, require a PR for `develop`, `master`, `release/*` and
  `hotfix/*`, and protect `develop` from deletion;
- block direct pushes, force pushes and deletions on `master`, `release/*` and `hotfix/*`, and let
  the creation of a new `release/*` ref succeed while refusing later updates;
- require `master-merge-gate` for every PR to `master`, and the project's own validation check
  when the project has one;
- require a review on every PR to `master`; with a single maintainer, that person records in the PR
  that they have reviewed it;
- protect `.github/workflows/master-merge-gate.yml`, `.github/scripts/run-master-gate.sh` and
  `.github/scripts/master-merge-gate.py` on `develop` with the host's rules, because GitHub runs
  this `pull_request_target` workflow from the default branch and a checked-in workflow cannot
  stop an authorised maintainer changing the gate later;
- in a public repository, allow this workflow's `pull_request_target` event in the repository's
  Actions event policy; otherwise the gate does not run and its required check never reports;
- protect `release-v*` tags against updates and deletions.

## Adopt an existing project

1. Create `develop` from the current default branch (`main`, or `master` where the project already
   has one) and keep an existing `master`; if there is none, create it at the same commit. Make
   `develop` the default branch in the host settings. When the project has `main`, delete it once
   `develop` is the default.

   ```bash
   git switch main                # or master
   git branch develop
   git branch master              # only when master does not exist yet
   git push -u origin develop master
   git switch develop
   git push origin --delete main  # only when the project has main
   git branch -d main             # only when main exists locally
   ```

2. On a feature branch from `develop`, sync the tooling and gate files as the `create-project` skill
   describes, and open the PR to `develop`.
3. If `master` is no longer the generator's initial commit, first raise the manifest version on
   `develop` above the version on `master`. Then cut the first release with
   `.agents/bin/agent-release prepare`. Merging its `release/v<x.y.z>` PR removes the
   development-stage paths still on `master`.
