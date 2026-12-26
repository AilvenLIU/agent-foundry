# Server-local artefact store

## Layout and access

- The root is `/data/ci-artifacts/<repository>`, or `~/data/ci-artifacts/<repository>` resolved to
  an absolute path. It is separate from deployment roots, databases and the runner workspace, and
  is fixed in host configuration, never chosen by a workflow input.
- The self-hosted runner's account owns the store. `deploy` reads one selected record through the
  host helper and can neither write nor prune.
- A GitHub-hosted build gets neither identity. It uses a separate write-only endpoint that accepts
  one digest-checked record, or builds and promotes in the same protected job. If neither exists,
  stop and ask for it to be provisioned; do not fall back to GitHub storage.

## Records

- A record is the bytes plus a manifest: repository, branch, source SHA, run id, release id,
  digest, target compatibility (OS, architecture, ABI, CUDA), creation time and status.
- Write it to a staging directory on the same filesystem, verify the digest and archive paths, then
  rename it into place. A committed record is immutable.
- Downstream jobs refer to the record id and digest, and fail if either is missing or different.

## Retention

- Keep the three newest verified default-branch records, plus every record marked `live`,
  `rollback`, `pinned`, `held` or `activating`. Pull requests, other refs and failed builds keep
  nothing.
- Prune after a successful commit and from a host timer, under a per-repository lock. Mark a record
  `activating` or `held` under the same lock before promoting it, so pruning cannot race.
- Pruning has a dry run, stays inside the store, does not follow symlinks, and stops on a malformed
  manifest or unknown state instead of deleting. Monitor free space and failed runs.
