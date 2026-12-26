---
name: service-cicd
description: GitHub Actions CI, automatic deployment and release for this owner's services. Use when writing, reviewing or debugging workflows, self-hosted runners, artefact hand-off between jobs, GPU or wheel builds in CI, release tags, or the CI side of a deployment. For the host side, use deploy-service.
---

# Service CI/CD

These are settled decisions. A project departs from one only through its own written, reviewed
policy; a workflow input, an existing workflow or a host convention is not an exception.

## Pipeline

```text
validate -> build once -> store locally -> deploy (protected) -> verify -> tag
                                               `-> failure: keep or restore the last good release
```

- CI runs the project's own build and test commands. It does not define a second build graph.
- The artefact is built once, and publishing and deployment promote those exact bytes by digest.
  No job rebuilds, or resolves a branch, a tag or `latest`, later in the pipeline.
- Automatic publication and production deployment happen only on a `push` to `master`, for the
  exact `github.sha`. Pull requests, tags, schedules, manual dispatch and other branches never
  deploy automatically. A manual deployment or rollback is an operator action that still promotes a
  verified artefact from `master`.
- Deployments are serialised per environment with `cancel-in-progress: false`. Read the branch tip
  again immediately before activation, because serialising does not stop a rerun of an old commit.
- Rollback is a separate protected workflow that selects a retained release and uses the same host
  helper and health checks. It never rebuilds.
- A failed gate stays failed. Keep the evidence and the last good release; do not weaken the gate.

## Artefact storage

GitHub Actions artefact storage is off by default for every purpose: build output, tests,
diagnostics, deployment and rollback. Artefacts go to a fixed store on the build server; read
[artifact-store.md](references/artifact-store.md) before moving bytes between jobs or hosts.

- `actions/upload-artifact`, `actions/download-artifact` and the equivalent API or CLI need both a
  technical reason why the store or a direct transfer cannot work and the user's explicit request
  for that upload. Such an upload holds nothing secret, sets `retention-days: 1`, states its reason
  in a comment and is never the source of a release or rollback.
- GitHub Release assets, GitHub Packages and GHCR are publication, not transport: only when the
  user asks for that surface.

## Trust boundaries

- Pull-request jobs get no secrets and no write permissions. Never run untrusted checkout contents
  under `pull_request_target`.
- `permissions` are explicit and minimal; only the job that needs a write scope has it.
- Pin every third-party action to a full commit SHA, with the release in a comment. Take the SHA
  from the action's repository when you write the workflow.
- Treat event fields and dispatch inputs as hostile: validate them, pass them through `env`, and
  never interpolate them into a shell or SSH command.
- Production secrets live in protected GitHub environments, one credential per repository and
  environment. Prefer short-lived identity federation to stored keys.
- The deploy job runs on a GitHub-hosted runner, connects over SSH as the unprivileged `deploy`
  account with the host key pinned, and calls one fixed host command with validated scalar
  arguments. It does not upload and run scripts.
- A self-hosted runner is compute only. Its account differs from `deploy` and holds no deployment
  key, sudo rule or production path. See [self-hosted-runners.md](references/self-hosted-runners.md).

## Tags and releases

- When a project tags releases, a separate job with the only `contents: write` creates
  `release-v<major>.<minor>.<patch>` after that SHA has deployed successfully. The version comes
  from the manifest at that commit. Tags are created once and never moved or deleted; a correction
  takes the next version, and a rerun on a tagged commit succeeds without changing anything.
- A deployment id such as `master-<timestamp>-<sha>` belongs in the artefact and host records, not
  in Git tags.
- The branch model and the `master` promotion flow are in the `branch-governance` skill.
- A retry may finish missing publication surfaces, but fails if a published version already exists
  with different bytes.

## Evidence

A green deploy job proves only that the workflow ran. Have the host command return its configured
target label, the release id, the source SHA and the activation time, and fail the job when they do
not match the run. An old unit timestamp or a missing release record after a green run means the
secret points at another host: stop and compare, do not rerun.

For CUDA runners, build caches and wheels, read [gpu-and-wheels.md](references/gpu-and-wheels.md).
Check workflows with `actionlint`.
