---
name: deploy-service
description: Host-side deployment of this owner's services. Use when choosing a deployment or database path, writing activation or rollback helpers, systemd units, host bootstrap, reverse proxy, TLS, DNS or firewall changes, or when a deployed service or its Cloudflare edge returns 502, 521 or 525. For GitHub Actions, use service-cicd.
---

# Deploy a service

These are settled decisions. A project departs from one only through its own written, reviewed
policy; existing host convention is not an exception.

Before changing a host, list what it already runs: mounts and free space, listeners on IPv4 and
IPv6, services, containers, timers, proxies, VPN, DNS, certificates and backups. Preserve a sound
layout rather than moving a live service to match this page. Ask before changing DNS, firewall
policy, credentials, production data, privileged commands or retention that deletes.

## Paths

- Deployment root: `/data/www/<service>`; otherwise `~/data/www/<service>` in the `deploy`
  account's home; otherwise another approved data volume. Never `/var`, `/srv`, `/opt`, `/usr` or
  another system hierarchy.
- Local database: `/data/database/<service>`, with the same fallbacks, outside every release and
  not under `/var/lib`. `deploy` owns the parent; the engine's account owns only its own child
  directory. Deployment, rollback and pruning never touch it. Migrations, restores and deletions
  are separate, explicitly authorised operations.
- The root is absolute, fixed in host configuration and checked after resolving symlinks. No
  branch, release id or workflow input selects it.

```text
<root>/releases/<release-id>/   immutable
<root>/staging/                 same filesystem as releases/, so that a rename is atomic
<root>/shared/                  uploads and other persistent state
<root>/metadata/  <root>/locks/
<root>/current -> releases/<release-id>
```

The proxy serves only `current`, never staging, metadata, helpers or `.git`.

## Identities

- `deploy` is an unprivileged account that owns the service root. Its SSH key is per repository and
  environment and allows one forced command: no shell, PTY or forwarding.
- Privileged steps go through a persistent, root-owned helper, allowed by an exact `sudo -n` rule or
  forced command. Never run a freshly uploaded script as root. Never give CI general sudo, the
  Docker socket, unrestricted `systemctl`, a package manager or an interpreter.
- The service runs under its own account with only the access it needs. A CI runner on the same host
  is a third account that cannot write anything `deploy` owns.

## Activation

Production receives an immutable CI-built artefact: no `git pull`, dependency installation or
compilation on the host. The helper validates everything again, since CI is not a host security
boundary:

1. Take the per-environment lock.
2. Check the release id, SHA, digest, archive paths (no absolute paths, `..`, links or devices) and
   compatibility (OS, architecture, Python and C++ ABI, CUDA driver) while the old release is live.
3. Stage, then rename into `releases/`. An existing release directory is verified, not overwritten.
4. Record the previous release, then switch `current` atomically, or start exactly the intended
   units or containers. Refuse unknown or duplicate instances. Containers run by digest.
5. Check health: release identity, the exact process set, loopback, worker progress and not just an
   open port, ingress with the real host name, one representative request, and the native library or
   a kernel where the service uses them.
6. Only then mark the release live. On failure restore the previous one.

- Rollback selects a retained, verified release and uses the same helper. If a migration is not
  backward compatible, rollback is a deliberate operator decision, not automatic.
- Keep the live release and a known good one. Pruning has a dry run, preserves live, rollback,
  activating, pinned and held releases, does not follow symlinks and stops on unknown metadata.
- When a deployment turns red, check the proxy and other host services first: an ingress check fails
  whichever release is active.

## References

- [host-bootstrap.md](references/host-bootstrap.md): restart policy for host services, TLS and DNS
  cut-over, firewall.
- [ingress-diagnostics.md](references/ingress-diagnostics.md): IPv4 and IPv6 listeners, 502, 521
  and 525.
