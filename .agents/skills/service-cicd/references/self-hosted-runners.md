# Persistent self-hosted runners

Assume that anyone who can start a workflow can run arbitrary code as the runner's account.

## Boundary

- Register it for one private repository. Fork code from a public repository never reaches a
  persistent runner.
- Use a dedicated account without login or sudo, in only the device groups its jobs need. Membership
  of the `docker` group is root on that host, so it does not separate CI from a co-located service.
- If CI and production share a machine, their accounts, credentials, groups, helpers, sockets and
  writable paths do not overlap.
- Give it specific labels (repository, architecture, hardware); do not route by `self-hosted` alone.

## Bootstrap

One committed script, run as root and safe to run again:

- creates the account and its work, tool and cache directories. Fix ownership of the whole cache
  tree: if root created a parent directory, other tools cannot create siblings in it;
- installs system packages, compilers and swap. Workflow steps never use sudo, and a job never
  creates swap or another host resource, because on a persistent host those accumulate;
- downloads a pinned runner release and checks its SHA-256, never `latest`;
- registers with a short-lived token that is not written to a file or log;
- adds a systemd drop-in with `Restart=on-failure` and `RestartSec=10`, and an explicit `PATH`. The
  service otherwise inherits root's `PATH` from installation and misses `~/.local/bin`;
- refuses to restart or upgrade while a job is running.

## Workflows

- Nothing is destroyed between jobs: use run-specific paths and clean up sensitive files.
- Prefer a local build cache, partitioned by repository and trust class, with the compiler, toolkit
  and ABI options in the key. A miss may cost time, never correctness.
- Some composite actions bootstrap their own interpreter and fail on a persistent host. Use a pinned
  setup action followed by the tool's own CLI.
- A first failure under a newer host toolchain is often a real latent defect. Reproduce it before
  calling it runner noise.
- One machine is evidence for one OS, architecture and GPU generation only.
- After setup, run the workflow twice to expose leftover state.
