# Full hide.me dataplane implementation and acceptance gate

This branch is the single integration line for the complete hide.me SOCKS5 service. It is intentionally based on the exact-kernel-match implementation and does not change PassWall, OpenRung, LAN DHCP, global resolver configuration, or the system default route.

## Required activation order

1. Verify account token, provider TLS trust, provider response schema, endpoint literal, peer keys, tunnel addresses, and keepalive. Never log credentials, access/session tokens, private keys, preshared keys, or provider response bodies.
2. Resolve and pin only the hide.me API and WireGuard endpoint control-plane destinations through the existing WAN path. This must be explicitly exempt from PassWall interception without changing PassWall configuration. A normal curl request or a routing-table guess is not proof of bypass.
3. Create the package-owned WireGuard interface and assign only the provider-issued tunnel addresses. Do not add provider DNS to the system resolver.
4. Install an isolated routing table and policy rule for the SOCKS outbound mark. The table must contain a terminal unreachable default before the listener can start; the tunnel default route is added with a preferred metric. IPv4 and IPv6 are separate acceptance cases.
5. Install a package-owned nftables kill switch before enabling the tunnel or SOCKS process. It must block marked SOCKS egress unless the output interface is the package-owned WireGuard interface. Rules must be narrowly scoped and removable without flushing unrelated firewall state.
6. Start the SOCKS engine only after every previous step has been verified. Bind exactly to 127.0.0.1:44026. The SOCKS outbound must set the dedicated mark and support TCP CONNECT and UDP ASSOCIATE.
7. Verify the listener, route lookup, nftables rules, and an actual egress probe. Only then report service_ready=true.
8. On stop, failure, crash recovery, firewall reload, or tunnel loss, stop the SOCKS process first, retain the kill switch while dismantling routes/interface, then remove only package-owned rules and state. Never fall back to WAN.

## Non-negotiable control-plane constraint

hide.me API and selected-server control traffic must bypass PassWall without depending on PassWall's local SOCKS listener and without editing PassWall configuration. The provider transport currently uses a dedicated SO_MARK preload helper with the target-specific full mark `0x000000ff`; marked DNS resolution is handled by a separate helper. The WireGuard outer UDP socket is configured with the same mark. This is an implementation path, not yet target-device certification.

The exact mark must be checked against the installed PassWall output rules before any provider request or tunnel activation. If the mark cannot be applied/read back, DNS cannot be resolved through the marked resolver, the marked route does not select the intended WAN, or the installed PassWall rules differ, abort. Never fall back to PassWall SOCKS, the system resolver, or an unmarked WAN request.

## Current repository blockers (not certified)

- The provider connect adapter has not been tested against a live hide.me account on the target firmware.
- The returned tunnel address semantics must be confirmed against the provider response contract before assigning addresses to the interface.
- The provider control-plane mark, marked DNS resolver, and WireGuard outer mark are implemented, but no target-device PassWall counter and WAN packet-capture proof exists; endpoint bypass is not certified.
- An isolated IPv4 policy-routing table, IPv6 terminal-unreachable route, and package-owned nftables kill switch are implemented in the standalone dataplane helper, but runtime behavior and firewall-reload recovery are not certified.
- A sing-box SOCKS5 launcher is implemented and the package declares the OpenWrt 24.10 `sing-box` feed dependency. The launcher has host contract coverage, but the final IPK dependency resolution and target binary compatibility still require CI/device validation.
- The init service lifecycle is deliberately not wired to activate these components yet.
- There is no end-to-end TCP/UDP or WAN-leak test on physical, QEMU/KVM, and PVE LXC systems.

## Acceptance matrix

| Test | Required result |
|---|---|
| No token / invalid token | No interface, no listener, service remains stopped |
| Provider TLS pin/CA failure | Abort; no insecure fallback |
| Provider response malformed | Abort; no secret output in logs |
| PassWall enabled or disabled | hide.me control plane bypasses PassWall; no dependency on PassWall SOCKS |
| Tunnel absent or handshake lost | SOCKS egress blocked; no WAN fallback |
| IPv4 TCP CONNECT | Egress address belongs to hide.me |
| IPv6 TCP CONNECT | Egress address belongs to hide.me, or IPv6 is explicitly disabled for this service |
| UDP ASSOCIATE | UDP egress belongs to hide.me; no direct WAN leak |
| Stop/restart/firewall reload | Only package-owned rules are touched; kill switch remains fail-closed during transitions |
| PVE LXC without host WG capability | Clear error; no attempt to install or load host kernel modules in the container |
| QEMU/physical ABI mismatch | Refuse kmod installation; no force flags or ABI bypass |

## Release gate

A successful SDK build is a packaging check only. A release is blocked until all applicable rows above have automated tests and live-device evidence. The LuCI UI must report "未完成设备验证" rather than "已就绪" until the runtime checks actually pass.

## PassWall control-plane bypass investigation

The collected Openwrt-Lxc3 device uses exact full-mark comparisons: `meta mark 0x000000ff return` in IPv4 output mangle/NAT and IPv6 output mangle. This is not a low-byte masked comparison. The package's data-plane mark remains `0x484d`; it must not be confused with the control/outer mark `0x000000ff`.

Current implementation in this branch:
- Provider API curl sockets are launched with the SO_MARK preload helper and are required to pass a socket-mark readback check.
- Provider hostname resolution uses the dedicated marked DNS resolver, then curl pins the resolved IPv4 address with `--resolve`.
- WireGuard's outer socket mark is configured as `0x000000ff` and read back after interface setup.
- The dataplane preflight requires the target PassWall chains to contain the exact full-mark return rule when PassWall is present.

These mechanisms have source and host-CI coverage, but they are not yet certified on the target OpenWrt/PVE device. The existing LXC3 route lookup to WAN is useful evidence only; it does not prove that a live provider socket has the mark, that the PassWall counters increment, or that packets reach the intended WAN interface.

Acceptance evidence must include the actual installed PassWall version and active rules, SO_MARK readback from the real provider process, marked DNS resolution, policy route lookup for actual provider API and WireGuard endpoint addresses, PassWall exemption counter increments, and packet capture proving direct WAN egress. Do not modify PassWall UCI/rules for this test.

## Control-plane mark implementation and remaining proof

The current implementation uses a per-process preload helper rather than a broad UID-based nftables exemption. The helper applies `setsockopt(SOL_SOCKET, SO_MARK, 0x000000ff)` to provider transport sockets and fails socket creation if the mark cannot be applied. The marked DNS resolver independently marks its DNS socket and returns a pinned address for curl. WireGuard's outer socket uses `FwMark=0x000000ff`.

This is intentionally scoped to hide.me control traffic and the WireGuard outer transport. It must not be exported globally or applied to LuCI, PassWall, OpenRung, or unrelated services. The dedicated SOCKS outbound uses a different data mark, `0x484d`, and must route only through the hide.me policy table.

Still required on each supported target:
- Confirm the installed PassWall chains and full-mark exemption match the device under test.
- Read back SO_MARK from a real provider transport socket and verify marked DNS queries.
- Confirm actual API and WireGuard endpoint route lookups select the intended WAN.
- Observe PassWall exemption counters increment and capture packets on the WAN interface.
- Verify no IPv6 control/data traffic escapes when the target has no IPv6 WAN route; keep IPv6 disabled or blocked until separately accepted.

If any check fails, keep provider transport and service activation blocked. Do not fall back to PassWall SOCKS or unmarked system DNS.

## Provider session release contract (verified against upstream client source)

The dynamic connect response's `sessionToken` is not decorative metadata. The hide.me Linux client constructs a provider-side disconnect request containing the selected server short name (`host`), `domain: "hide.me"`, and the session token, then POSTs it to the same resolved server endpoint at `/v1.0.0/disconnect`. The upstream request type rejects an empty session token. The router shell integration inspected in parallel does not implement this release operation, so it must not be treated as proof that the session is released.

Required lifecycle for this plugin:

- Keep the returned session token only in a root-owned, mode-0600 runtime file associated with that specific connection attempt. Never put it in UCI, LuCI status, process arguments, logs, or diagnostic output.
- Record the exact provider host and resolved endpoint used for the successful connect; do not recompute a different host/IP during disconnect.
- On orderly stop or failed activation after provider session creation, issue the allow-listed HTTPS POST disconnect request with `host`, `domain`, and `sessionToken`; validate the HTTP result without logging the body.
- Local safety teardown must not depend on provider release succeeding: stop SOCKS, retain the kill switch, dismantle local routing/interface, and then make a bounded best-effort release attempt using the recorded endpoint. A remote API failure must never cause WAN fallback or leave local traffic unprotected.
- Clear the local session token after the release attempt and report remote release failure as a cleanup warning, not as proof of successful release. Retry semantics and provider-side idempotence have not been established.

This contract is based on the upstream client's `DisconnectRequest` and `Client.Disconnect` implementation. It is source-level confirmation, not a live API transaction.


## Target-device evidence: Openwrt-Lxc3 (2026-12-09)

Read-only diagnostics were collected from the user's PVE LXC3 target. This is evidence for this specific device/configuration, not a universal PassWall contract.

- OpenWrt 24.10.8, kernel `6.2.16-3-pve`, x86_64; installed package `luci-app-passwall 25.4.1-r1`.
- PassWall is enabled and `localhost_proxy=1`; configured TCP node SOCKS port is `1070`.
- Firewall uses nftables 1.1.1. The active `inet passwall` output route/mangle hook is at priority `mangle - 1`.
- IPv4 `PSW_OUTPUT_MANGLE` and `PSW_OUTPUT_NAT` contain exact `meta mark 0x000000ff return` rules. IPv6 `PSW_OUTPUT_MANGLE_V6` also contains exact `meta mark 0x000000ff return`. These are full 32-bit mark comparisons, not masked low-byte comparisons.
- The same output chains contain OpenRung's exact `meta mark 0x00004f52 return` guard. This is distinct from the `0x000000ff` exemption.
- IPv4 policy routing has `fwmark 0x1 lookup 100`; table 100 has a local default route. The main IPv4 default route is via `10.10.13.1 dev eth4`. No IPv6 default route or global IPv6 address was present in the captured state.
- The diagnostic output did not capture a hide.me process/socket mark, a route lookup to the actual provider API/WireGuard endpoints with mark `0xff`, or packet capture proving direct WAN egress. Therefore `SO_MARK=0xff` is a candidate to test, not a certified bypass.
- Because the captured IPv6 state has no WAN default route, IPv6 control-plane connectivity cannot currently be certified. The plugin must explicitly disable IPv6 for its own service or fail closed until a separately validated IPv6 WAN path exists; it must not rely on an implicit fallback.

Next acceptance test: create a disposable test socket that sets the complete mark to `0xff`, then verify its actual route to the resolved API and WireGuard endpoint addresses and capture packets on `eth4`. Also confirm the mark is visible to both the PassWall mangle and NAT output chains. Do not modify PassWall rules or UCI for this test.


## Follow-up route lookup evidence: Openwrt-Lxc3 (2026-12-09)

The user ran read-only `ip route get` checks on the target:

- `ip -4 route get 1.1.1.1 mark 0xff` selected `via 10.10.13.1 dev eth4 src 10.10.13.30`.
- `ip -4 route get 1.1.1.1 mark 0x4f52` selected the same WAN route and source.
- `ip -6 route get 2606:4700:4700::1111 mark 0xff` returned `Network is unreachable`.
- The user re-listed `PSW_OUTPUT_MANGLE`, `PSW_OUTPUT_NAT`, and `PSW_OUTPUT_MANGLE_V6`; all retain exact full-mark `0x000000ff return` rules. The `0xff` counters shown in the output were still zero.

Interpretation and limits:

- The IPv4 route lookup shows that a packet carrying mark `0xff` would use the existing main WAN route via `eth4`; it does not establish that an actual provider socket has that mark, that PassWall's nftables return rules were hit, or that packets were observed on the WAN.
- The `0x4f52` lookup also selects `eth4`; therefore route lookup alone does not distinguish PassWall bypass behavior between the two marks.
- The zero counters mean this output does not yet show a real `0xff` packet matching the PassWall exemption.
- IPv6 is currently unavailable for this destination because there is no usable IPv6 route. The plugin must disable IPv6 for its own control/data plane or fail closed until an IPv6 WAN path is separately configured and validated.
- Do not treat the candidate `SO_MARK=0xff` as certified. The remaining proof is a disposable real socket with `SO_MARK=0xff`, nftables counter/trace observation, and packet capture on `eth4` to the actual resolved provider API/WireGuard endpoint. This test must not change PassWall UCI/rules or system routing.

## Control-plane implementation status

The per-socket SO_MARK helper, marked DNS resolver, provider API integration, and WireGuard outer mark are now present in the development branch. Host-side CI exercises the helper and resolver, and source-level contract tests check mark consistency. This does not prove behavior on the target OpenWrt kernel, musl runtime, PassWall rules, or WAN path. Device acceptance remains mandatory before enabling the provider lifecycle.

## First isolated dataplane implementation (not activated)

The branch contains a dedicated dataplane-start / dataplane-stop pair. The start helper currently:
- Refuses a pre-existing interface, nftables table, routing-table contents, or policy-rule priority.
- Installs the package-owned output guard and terminal unreachable routes before creating the WireGuard interface.
- Uses data mark `0x484d` for SOCKS policy routing and outer WireGuard mark `0x000000ff` to match the target PassWall exemption.
- Generates the WireGuard configuration with only the outer `FwMark=0x000000ff`, then verifies the live `wg show ... fwmark` readback.
- Configures the provider IPv4 tunnel address and IPv4 tunnel default route. IPv6 remains explicitly blocked by the unreachable policy route and is not certified.
- On partial failure, removes a partially-created interface but retains the kill switch and fail-closed policy state.

The stop helper refuses to tear down the dataplane while the SOCKS PID is alive. It removes the interface and policy state before deleting the package-owned nftables table. It never flushes unrelated firewall state.

This is an implementation milestone, not service activation or runtime certification. The dataplane is not wired into init; SOCKS engine packaging/implementation is not complete; real hide.me authentication, tunnel handshake, TCP/UDP SOCKS, PassWall counters, and WAN leak tests remain outstanding. The init script must continue to refuse service startup until all gates pass.


The branch now contains a dedicated dataplane-start / dataplane-stop pair. The start helper:

- Refuses a pre-existing interface, nftables table, routing table contents, or policy-rule priority.
- Installs the inet hideme output guard before route or interface creation. Only packets carrying the exact 0x484d data mark are rejected when their output interface is not hideme0.
- Installs IPv4 and IPv6 policy rules at priority 10426 and terminal unreachable default routes in table 226 before creating the interface.
- Converts only validated WireGuard peer fields into wg setconf syntax and sets the WireGuard outer socket mark to 0x484e.
- Configures only the provider IPv4 tunnel address and IPv4 tunnel default route. The marked IPv6 table remains unreachable.
- On partial failure, removes a partially-created interface but deliberately retains the kill switch and fail-closed policy state.

The stop helper refuses to tear down the dataplane while the SOCKS PID is alive. It removes the interface and policy state before deleting the package-owned nftables table. It never flushes unrelated firewall state.

This is an implementation milestone, not activation or runtime certification. The init script continues to refuse service startup. The provider control-plane mark 0xff and outer WireGuard mark 0x484e still require real target nftables-counter and WAN packet-capture evidence; the current mock test cannot establish that. The target LXC3 also remains IPv6-disabled for this service.
