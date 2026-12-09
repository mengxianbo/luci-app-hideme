# Implementation status

## First runtime scaffold

The initial runtime scaffold adds:

- A disabled-by-default UCI configuration with fixed loopback endpoint `127.0.0.1:44026`.
- An init service that validates the fixed listener and server hostname.
- A CLI entry point for service control and health reporting.
- A deliberate fail-closed startup gate: no SOCKS listener or tunnel is started until provider authentication, isolated routing/firewall, and SOCKS adapters are present and certified.

This scaffold does not claim to connect to hide.me. The service refusing to start is intentional; it prevents a partially implemented proxy from silently using the ordinary WAN.

## Next implementation units

1. Provider adapter: authentication/token refresh and dynamic WireGuard peer negotiation, with strict TLS validation and secret-safe output.
2. Dataplane adapter: dedicated WireGuard interface, endpoint bypass route, policy table, terminal unreachable rules, and package-scoped nftables kill switch.
3. SOCKS adapter: sing-box inbound on loopback with a dedicated routing mark and TCP/UDP leak tests.
4. Atomic activation: install and verify every protection before opening the SOCKS listener; tear down in reverse order on any error.

No scripts in this scaffold modify PassWall, OpenRung, DHCP, global DNS, or the main default route.

## HTTPS transport layer added

A first provider transport primitive is now installed at `/usr/libexec/hideme/provider-api`:

- Public server-list requests are restricted to the audited path and use curl `--pinnedpubkey` with the upstream hide.me API pin.
- Per-server authentication/connect requests are restricted to the two audited endpoints and use the bundled hide.me CA certificate.
- Both paths require HTTPS/TLS 1.2+, disable redirect following, and enforce connection/overall timeouts.
- The server API accepts JSON only through stdin; response bodies are returned to stdout for a future parser and are not logged.
- Missing CA material, unsupported curl pinning, hostname validation failures, and TLS errors are fatal. There is no unpinned fallback.

This is only a transport primitive. It does not yet implement credential prompting/storage, token parsing/refresh, dynamic WireGuard response validation, tunnel activation, or SOCKS5. The init service remains intentionally blocked and the package is not yet ready for use.


## Interactive account login added

The package now includes an interactive login helper at /usr/libexec/hideme/login. It reads username/password from the controlling TTY, sends the audited JSON request, accepts only the upstream-observed JSON string token response, and stores only the access token under /etc/hideme/ with root-only permissions. Passwords are not saved in UCI or files.

This is a login-only unit. Token refresh, connect-response parsing, WireGuard setup, dataplane isolation, and SOCKS5 remain unimplemented. The init service remains intentionally blocked; no live provider authentication or device test is claimed.


## LuCI credential form

The LuCI overview now includes username and masked-password fields with a dedicated login action. Credentials are submitted only over HTTPS to the package's restricted rpcd hideme.login method. The form fields are explicitly excluded from UCI writes and cleared after the RPC completes. The backend sends the provider authentication request and persists only the access token with root-only filesystem permissions.

The login UI and RPC bridge are committed, but still require validation on a running OpenWrt 24.10.8 image (rpcd plugin discovery/ACL, LuCI RPC invocation, and a real provider login). This does not enable the VPN data plane.


## Terminal-independent LuCI operation

The login backend is RPC-only: it reads credential JSON supplied by rpcd and has no TTY, /dev/tty, stty, or interactive fallback. Account credentials are accepted only through the LuCI login form and are never written to UCI or a file. The legacy shell CLI is no longer installed as a package entry point. Service lifecycle remains managed by procd/init; normal account login and configuration do not require SSH or a terminal.

The LuCI login flow still requires validation on a live OpenWrt 24.10.8 system, including rpcd method invocation and a real hide.me account login. This change does not claim that the tunnel/SOCKS data plane is complete.


## RPC protocol audit and terminal-path removal

The rpcd executable-plugin protocol was checked against the OpenWrt rpcd implementation: `list` declares method argument types, and `call <method>` receives the JSON argument object on stdin and must emit a JSON object on stdout. The current helper follows that transport contract. The LuCI RPC declaration was corrected to request the entire reply object (the `expect` option accepts a single selector) and to reject ubus call errors.

The old `root/usr/sbin/hideme` terminal-oriented CLI source has been deleted and is no longer part of the package. A repository search for `/dev/tty` and `stty -echo` returned no matches. Shell scripts remain only as internal OpenWrt service/RPC backend components; users do not need a shell or terminal to operate the plugin.

Still not device-certified: rpcd discovery and ACL behavior, browser-to-ubus login, provider credentials, and all VPN dataplane functions require an actual OpenWrt 24.10.8 test system.


## Dynamic WireGuard negotiation adapter (implementation in progress)

A first dynamic connection adapter is now present at `/usr/libexec/hideme/provider-connect`:

- Generates a fresh WireGuard private/public key pair locally; only the public key is sent to hide.me.
- Sends the audited `connect` request using the stored access token.
- Handles one HTTP 401 token-refresh attempt, stores only the replacement access token atomically with mode 0600, and retries the same connect request once.
- Parses and validates the documented peer keys, endpoint, assigned IPv4/IPv6 addresses, DNS addresses, port, keepalive and session-token presence.
- Writes a root-only WireGuard config under `/var/run/hideme/wireguard.conf` and returns only non-secret metadata.
- Does not apply the WireGuard config, install routes, change DNS, start SOCKS, or activate any VPN traffic.

The provider transport now has an explicit status-returning request mode so HTTP 401 can be distinguished from TLS/transport errors. The existing login request path remains body-only.

**Not yet certified:** the adapter has not been exercised against a live hide.me account or a real provider response on the target firmware. Its generated configuration must not be applied until the independent endpoint-bypass route, policy-routing table, nftables kill switch, and atomic SOCKS activation are implemented and tested. The init service remains fail-closed.

## Remaining blocking work

1. Verify provider server discovery and the live response schema against a real account, without logging any credentials, tokens, private keys, preshared keys or response bodies.
2. Implement control-plane WAN bypass for hide.me API and WireGuard endpoint traffic without changing the main default route or PassWall/OpenRung configuration.
3. Implement a dedicated WireGuard interface and isolated IPv4/IPv6 policy routing with terminal unreachable rules.
4. Implement an nftables kill switch that is installed before the tunnel/SOCKS service and remains effective through firewall reloads, daemon restarts and tunnel loss.
5. Integrate a reproducibly packaged SOCKS5 engine with dedicated routing mark; test TCP CONNECT and UDP ASSOCIATE separately.
6. Implement atomic start/stop and test WAN leak behavior on physical, QEMU/KVM and PVE LXC hosts.


## Chinese LuCI dashboard and browser-only operation

The LuCI overview now provides a Simplified Chinese browser interface for account login, runtime status, WireGuard environment preparation, service settings, and the fixed PassWall SOCKS5 endpoint. The page exposes RPC actions for reading status and running the same guarded WireGuard preparation check; users do not need SSH or terminal commands for these operations.

The status page deliberately reports the VPN service as not ready while the isolated dataplane and SOCKS activation adapters remain uncertified. The environment-check button may install missing userspace tools or a strictly ABI-matched kernel package through the configured OpenWrt feeds. It reports the platform, kernel release, tools availability, and actual interface capability result. A failed check leaves the service blocked.

The browser dashboard is an operational UI scaffold, not a claim that connect/disconnect/reconnect are already functional. Those controls will be enabled only after the VPN lifecycle and kill-switch implementation is complete and tested.



## Full dataplane hardening: provider configuration safety correction

The provider negotiation adapter now emits the provider-assigned IPv4 and IPv6 interface addresses in the WireGuard interface stanza, explicitly sets `Table=off`, and combines dual-stack peer AllowedIPs into one directive. This prevents a future `wg-quick` activation from implicitly installing routes or changing the system default route. The provider adapter still does not bring the interface up.

A static CI contract test now checks these invariants and verifies that provider negotiation itself does not add routes, rules, modify network UCI, or touch resolver configuration.

**Still blocked:** provider API and per-server requests currently depend on the PassWall SOCKS proxy. This does not satisfy the intended independent control-plane bypass. No tunnel, policy routing, nftables kill switch, or SOCKS listener is enabled by this change. The init service remains fail-closed pending those components and live-device verification.



## Provider address validation hardening

The dynamic connect adapter validates provider-supplied endpoint, tunnel CIDR, and DNS literals using strict IPv4/IPv6 syntax and family/prefix checks before writing the WireGuard config. Validation is independent of the host routing table, so a valid IPv6 address is not rejected merely because the host currently lacks an IPv6 default route. Invalid, malformed, or family-mismatched addresses abort negotiation.

This is input validation only. It does not certify provider response authenticity beyond the existing TLS checks, establish endpoint bypass, create a tunnel, or enable the SOCKS dataplane. Service startup remains blocked.

## Upstream hide.me dynamic WireGuard contract cross-check

The provider adapter was cross-checked against hide.me's published OpenWrt integration guide and the upstream `eventure/hide.client.routers` implementation. The documented dynamic flow sends a locally generated public key to the per-server `connect` endpoint; the provider returns a peer public key, preshared key, endpoint, assigned IPv4/IPv6 CIDRs, DNS IPv4/IPv6, a persistent-keepalive value, and a session token. The upstream OpenWrt client normalizes the keepalive field by removing a trailing nine-zero nanosecond suffix before writing the seconds value to WireGuard. Our adapter performs the same normalization and bounds the result to WireGuard's supported 0–65535 interval.

The current adapter's expected JSON names and array positions match that upstream client: `endpoint.IP/Port`, `allowedIps[1..2]`, and `DNS[1..2]`. This is a source-code compatibility cross-check, not a live response capture and not proof that the provider's API contract cannot change.

Remaining provider risks:
- No real account/API transaction has been performed from the target OpenWrt build; TLS, API behavior, token refresh and response parsing remain unverified at runtime.
- The adapter currently validates that `sessionToken` exists but does not yet persist it or implement a provider-side disconnect/release operation. That lifecycle must be resolved before repeated reconnects are considered production-ready.
- hide.me's published OpenWrt guide states that free-plan WireGuard is available through its native clients, while static WireGuard configuration is Premium-only. This plugin relies on the dynamic authenticated API flow, not a static configuration download; free-account eligibility still requires an actual account test.

The provider adapter remains negotiation-only. It must not activate the generated config, and the init service remains fail-closed until control-plane WAN bypass, isolated routing, kill switch, SOCKS5 and teardown behavior are implemented and device-tested.


## Provider session-token lifecycle finding

The upstream hide.me Linux client source confirms that the `sessionToken` returned by dynamic WireGuard negotiation is used for a provider-side disconnect operation: POST `/v1.0.0/disconnect` to the same server endpoint with JSON fields `host`, `domain: "hide.me"`, and `sessionToken`. The request rejects an empty token. The existing OpenWrt router script inspected does not provide equivalent explicit release behavior.

Our adapter currently checks that `sessionToken` is present but discards it after parsing. This is now a concrete lifecycle gap, not an unknown API question. Before any reconnect/stop workflow can be production-ready, implement root-only runtime storage tied to the exact connect endpoint and a restricted disconnect transport operation. Never log or expose the token. Local fail-closed teardown must complete even if the remote disconnect call fails; remote release is bounded best-effort cleanup and must not affect kill-switch state.

No disconnect request has been sent against a real account, and retry/idempotence behavior remains unverified. The service remains disabled.
