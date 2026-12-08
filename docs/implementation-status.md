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
