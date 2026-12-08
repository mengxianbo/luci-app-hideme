# Upstream provider flow audit: dynamic WireGuard

Audited source: `eventure/hide.client.routers`, file `openwrt/hidemevpn` (GPL-2.0). This document records behavior needed for a clean-room, package-scoped adapter; it is not permission to install the upstream netifd protocol unchanged.

## Confirmed request flow

1. The upstream client obtains an access token by POSTing JSON to `https://<server>:432/v1.0.0/accessToken`. The request contains `domain=hide.me`, the server's first hostname label as `host`, and either username/password or an existing access token.
2. It creates a fresh WireGuard private key locally with `wg genkey`, derives the public key with `wg pubkey`, then POSTs `domain`, `host`, `accessToken`, and `publicKey` to `/v1.0.0/connect`.
3. The connect response supplies the peer public key, preshared key, keepalive, session token, endpoint IP/port, tunnel addresses, and DNS values.
4. The upstream API helper uses a pinned public key for `https://api.hide.me/<path>`. The per-server control API uses a bundled hide.me root CA certificate and HTTPS on port 432; it can optionally pin hostname resolution to a known server IP with curl `--resolve`.
5. The upstream implementation stores the access token in UCI and refreshes it after an HTTP 401 response.

## Security constraints for this project

- Do not reuse upstream netifd protocol setup: it installs split-default routes for IPv4 and IPv6 and adds provider DNS to the system interface.
- Do not reproduce the upstream log line that prints the session token. Access tokens, session tokens, passwords, private keys, preshared keys, full API bodies, and generated WireGuard configs must never enter logs.
- Keep the generated private key and temporary WireGuard config in root-only files (`umask 077`, explicit mode 0600); remove them on every success and failure path.
- Treat the API response as untrusted. Validate JSON types, required fields, IP address syntax, port range, key encoding, keepalive range, and allowed address families before producing any configuration.
- Require authenticated TLS for both API hosts. The public API pin and per-server CA trust are distinct controls; do not silently substitute ordinary system TLS if the required pin/CA validation is unavailable.
- The upstream connect response includes a session token, but the inspected script only logs it; no refresh/renewal contract for an established session was established by this source inspection. Do not assume that the token is unnecessary or invent a renewal endpoint.
- The upstream script uses `curl --pinnedpubkey` for the public API and `curl --cacert` for the server API. Runtime support for the exact curl TLS backend/options must be checked before enabling either request path.

## Known upstream hazards not to import

- Its netifd helper adds `0.0.0.0/1`, `128.0.0.0/1`, `8000::/1`, and `::/1`, effectively steering system traffic into the tunnel.
- It adds tunnel DNS servers through netifd.
- Its connect function logs the session token.
- Its install/reinstall path writes system network protocol files, schedules cron jobs, and restarts the network service.

## Current implementation status

The repository still intentionally blocks service startup. This audit is a source-level contract only; no live credentials, provider requests, WireGuard activation, SOCKS5 traffic, or leak tests have been performed.
