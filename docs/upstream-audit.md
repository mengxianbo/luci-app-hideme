# hide.me upstream compatibility audit

Audit date: 2026-12-08

## Official provider documentation

- hide.me OpenWrt WireGuard guide: https://hide.me/en/help/setup-openwrt-wireguard/
- hide.me WireGuard client/dynamic-key explanation: https://hide.me/en/help/does-hide-me-work-with-any-wireguard-client/
- hide.me OpenVPN on OpenWrt: https://hide.me/en/help/setup-openwrt-openvpn/

Provider documentation states:
- Free-plan users can use hide.me's dynamic WireGuard implementation through supported hide.me client applications.
- Static WireGuard configuration files are Premium-only.
- The dynamic protocol generates a new client key pair for connection attempts and uses an HTTPS API exchange to register the public key.
- Free-plan OpenVPN is only available through hide.me's native client app; third-party OpenVPN configuration requires Premium.

## Upstream OpenWrt implementation

Repository: https://github.com/eventure/hide.client.routers

The upstream OpenWrt script obtains and stores an access token (not the account password), refreshes the token when possible, fetches server locations, creates WireGuard interface configuration via hide.me's API, and requires curl, wireguard-tools, and the WireGuard kernel module. Its existing OpenWrt 23.05+ integration also documents Lua and luci-lib-jsonc requirements.

### Critical incompatibility with this project

The upstream netifd protocol setup adds IPv4 split-default routes 0.0.0.0/1 and 128.0.0.0/1. It also adds IPv6 split-default routes 8000::/1 and ::/1. The upstream README explicitly notes that its connection currently becomes the default route for all traffic and that multiple interfaces can clash.

Installing its netifd protocol unchanged would violate this project's requirement not to alter the router's main default route.

## Required adaptation

- Reuse only the provider-approved dynamic authentication/key-exchange and server metadata flow, subject to GPL-2.0 obligations.
- Do not install the upstream netifd protocol or its route additions.
- Create a dedicated WireGuard interface with no automatic default-route installation.
- Use a dedicated policy-routing table for SOCKS daemon traffic only.
- Ensure control-plane requests to hide.me API and VPN endpoints bypass PassWall.
- Enforce a firewall kill switch for the SOCKS daemon's marked traffic, including IPv6.
- Bind SOCKS5 exclusively to 127.0.0.1:44026.
- Stop/reject relay traffic unless tunnel, route, and firewall invariants are verified.

## Build status

This audit does not mean the adapted implementation is complete. API compatibility, TLS certificate pinning, token lifecycle, server allocation, route policy, and SOCKS5 behavior must be implemented and tested before claiming a functional package.

## Source-level findings (2026-12-08)

The upstream `openwrt/hidemevpn` script was inspected beyond its README:

1. `req_api()` calls `https://api.hide.me/<path>` using curl public-key pinning (`--pinnedpubkey`). The upstream pin is a provider-specific trust anchor and must be revalidated against current provider documentation/source before reuse; it must not silently fall back to unpinned TLS.
2. The dynamic connection API uses HTTPS POST requests to `https://<server-host>:432/v1.0.0/accessToken` and `.../connect`. The request helper uses a bundled hide.me CA certificate and optional endpoint resolution override. The certificate and port are part of the provider protocol and require compatibility tests on the target curl TLS backend.
3. The access-token request supports either username/password or an existing access token. The connection request sends the access token and a freshly generated WireGuard public key. The private key is generated locally with `wg genkey`; it is not sent to the API.
4. A successful connection response includes peer public key, preshared key, keepalive, session token, endpoint IP/port, allowed IPs, and DNS values. The upstream code normalizes the keepalive value from nanoseconds to seconds.
5. The upstream script requires both IPv4 and IPv6 address/DNS fields to be present. This project must validate response fields and address families explicitly rather than assuming every provider response is complete.
6. The upstream script creates a temporary WireGuard configuration with mode-restricted permissions, applies it using `wg setconf`, then deletes the temporary file. The adapted implementation must also guarantee cleanup on every error and signal path.
7. The upstream script logs the returned session token. This is not acceptable here: session tokens, access tokens, private keys, preshared keys, and full API response bodies must never enter logs.
8. The upstream installer downloads and replaces its own script, writes netifd/LuCI/rpcd integration files, adds cron jobs, and restarts the network service. None of that installer behavior is to be used by this package.

## Implementation gate before enabling connections

The provider adapter must not be considered production-ready until all of the following are verified:

- TLS verification and pinning fail closed on mismatch and on unsupported TLS backends.
- API hostnames and endpoint IPs are validated before use; endpoint routing is installed as a narrow host route outside the tunnel, without modifying the main default route.
- Authentication and refresh behavior is tested without printing credentials or response payloads.
- The returned WireGuard configuration is parsed as data, validated, and applied without invoking the upstream netifd protocol.
- SOCKS TCP and UDP traffic is confined to the dedicated tunnel policy and is blocked when the tunnel or policy is unavailable.
- IPv4 and IPv6 leak tests pass, including tunnel-down, daemon restart, route deletion, and firewall reload scenarios.
