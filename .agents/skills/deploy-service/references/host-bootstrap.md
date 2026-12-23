# Host bootstrap

## Restart policy for host services

A deployed service depends on daemons it does not own: proxy, MTA, resolver, database, broker.
Distribution units often ship `Restart=no` with systemd's default `OOMPolicy=stop`, so one
OOM-killed child stops the whole unit until a person intervenes (`Result: oom-kill`). Give each one
an explicit policy as a drop-in, never by editing the packaged unit:

```ini
# /etc/systemd/system/<unit>.service.d/restart-policy.conf
[Unit]
StartLimitIntervalSec=300
StartLimitBurst=10

[Service]
Restart=on-failure
RestartSec=5
OOMPolicy=continue
```

- `OOMPolicy=continue` suits a master that respawns its workers. For a single-process service leave
  it out, so that the unit stops and restarts.
- After `systemctl daemon-reload`, the installer reads the effective values back with
  `systemctl show <unit> -p Restart -p OOMPolicy -p DropInPaths` and fails if they differ. A file on
  disk is not evidence.
- The unit is shared, so check its other users. A unit that heals itself no longer signals an OOM
  kill through its state; if alerts rely on that, detect OOM kills separately.

## TLS and DNS cut-over

1. Test the new origin with the real host name and SNI, before touching DNS.
2. Behind Cloudflare with an Origin CA certificate, use Full (strict).
3. Change only the intended web records; leave mail and other services alone.
4. Test IPv4 and IPv6 when both are published, and keep the old origin until the edge is healthy.

An origin certificate is not trusted by browsers, so a direct origin check is a diagnostic, not the
public path. Track certificate expiry.

## Firewall

Write down ports and routes first. Allowing only SSH, HTTP and HTTPS breaks VPN gateways, their DNS,
forwarding and NAT. Keep a provider console or other out-of-band access open while changing remote
access. Test from loopback, through the proxy, and from outside.
