# Ingress diagnostics

Find the first layer that fails, and change only that one.

```bash
dig @1.1.1.1 A <host>; dig @1.1.1.1 AAAA <host>         # a proxied name shows edge addresses
curl -i http://127.0.0.1:<port>/healthz                  # the application
curl -kI --resolve '<host>:443:<origin-ipv4>' https://<host>/
curl -g -kI --resolve '<host>:443:[<origin-ipv6>]' https://<host>/
curl -i https://<host>/healthz                           # the public path, without -k
```

| Evidence | Meaning | Look at |
| --- | --- | --- |
| Loopback refused | nothing listens on the upstream port | unit or container state, port mapping, activation |
| Origin 502 | the proxy works, its upstream does not | loopback health, proxy error log |
| Edge 521 | the edge cannot connect to the origin | listeners for both families, firewall, routes |
| Edge 525 | the TLS handshake with the origin failed | below |
| Origin healthy, public path not | edge or DNS configuration | proxy mode, records, TLS mode, cache rules |

A VPN or private resolver proves nothing about the public edge; test from outside as well.

## Both address families

Add the IPv6 listeners next to the IPv4 ones. Current Nginx enables HTTP/2 separately:

```nginx
listen 443 ssl;
listen [::]:443 ssl;
http2 on;
```

Run `nginx -t` first, use `reload` only if Nginx is running, then confirm the listeners with `ss -lntp`.

## Cloudflare 525

Do not change DNS, reissue the certificate or weaken the TLS mode before you know the cause.

1. Record the host name, UTC time and Ray ID. Test the apex and the canonical name separately.
2. Test every published origin address directly, as above. `-k` is expected for an Origin CA
   certificate.
3. If those succeed and another proxied host on the same origin works, compare the two virtual hosts
   in the output of `nginx -T`, not in the files you expect to be loaded: certificate, protocols,
   `ssl_ciphers`, `ssl_ecdh_curve`, client verification, `ssl_reject_handshake`, default server.
4. Give both the same TLS policy, run `nginx -t`, reload, and test the public path over IPv4 and
   IPv6, including the redirect target.

An empty packet capture means the capture did not start, not that no traffic arrived.

In production, do not repair by `docker pull`, a build on the host or a `latest` image. Restore the
last good release.
