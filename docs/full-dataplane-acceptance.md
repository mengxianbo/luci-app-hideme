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

The current provider transport helper requires the PassWall local SOCKS proxy. That conflicts with the intended design where hide.me's own API and WireGuard transport must bypass PassWall. Do not remove that proxy requirement and call the result "bypass": transparent proxy rules can still intercept direct curl traffic. A dedicated, narrowly scoped control-plane identity/mark and explicit route/firewall exemption must be designed and verified on the target firmware before enabling provider requests.

## Current repository blockers (not certified)

- The provider connect adapter has not been tested against a live hide.me account on the target firmware.
- The returned tunnel address semantics must be confirmed against the provider response contract before assigning addresses to the interface.
- There is no certified endpoint bypass implementation.
- There is no isolated IPv4/IPv6 policy-routing implementation or terminal unreachable route.
- There is no package-owned nftables kill switch with firewall-reload recovery.
- There is no packaged and reproducibly sourced SOCKS engine. The candidate sing-box must not be assumed present on every target feed.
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

The upstream PassWall source snapshot inspected during development suggested a low-byte mark exemption, but the actual target-device rules must take precedence. On the collected LXC3 device, the installed nftables expressions are exact full-mark comparisons: `meta mark 0x000000ff` (without a mask) in the IPv4 output mangle/NAT chains and the IPv6 output mangle chain. Do not describe this device's rule as a low-byte match.

Consequences for this package:

- The configured package mark `0x484d` does **not** equal the target device's exact exemption value `0x000000ff`.
- Do not assume that setting `0x484d`, removing curl's SOCKS proxy, or resolving the provider hostname directly bypasses PassWall.
- A possible exemption mark must be applied before PassWall's output interception and verified against the actual installed nftables/iptables rules. It must not collide with an unrelated policy-routing mark.
- Even if PassWall interception is bypassed, a separate routing check must prove that API and WireGuard endpoint packets leave through the intended WAN path, not through hide.me's own tunnel or another proxy.
- No control-plane bypass is implemented or certified yet. Keep the service disabled until a dedicated socket/identity marking design is implemented and tested on the supported OpenWrt/PassWall combination.

Acceptance evidence must include the actual installed PassWall version, `nft list ruleset` (or the active iptables-save output), the mark observed on a test socket, policy-rule lookup for both address families, and packet capture proving the provider API/WireGuard endpoint traffic exits WAN directly.

## Candidate design for a narrowly scoped control-plane exemption (not implemented)

The target device runs `luci-app-passwall 25.4.1-r1`. Its `inet passwall` output mangle chain is a route hook at priority `mangle - 1`; its `PSW_OUTPUT_MANGLE` and `PSW_OUTPUT_NAT` chains return only packets whose complete mark equals `0x000000ff`. The IPv6 output mangle chain has the same exact-mark return. The package's existing `0x484d` mark is not an exemption.

A candidate to test on the target image is a dedicated unprivileged service identity for provider API requests, with a package-owned nftables output base chain that matches only that identity and sets the complete packet mark to `0x000000ff` at a priority strictly earlier than the installed PassWall output chain (the collected target uses `mangle - 1`, so a candidate priority is `mangle - 2`, subject to on-device validation). This would let the installed PassWall exemption rule see the mark without editing PassWall UCI or its files.

This is a design hypothesis, not an implementation or a guarantee. Before adopting it, prove all of the following on each supported PassWall/nftables combination:

- The installed PassWall output chain priority and exact exemption expression match the inspected source; do not infer them from upstream alone.
- The package-owned chain is ordered before PassWall's output chain and marks only the dedicated provider identity, not all root traffic.
- The mark does not collide with mwan3, other policy-routing users, or other mark fields; inspect all active `ip rule` and nftables/iptables mark consumers.
- DNS packets and both TCP/UDP provider connections inherit the intended mark, and the API plus WireGuard endpoint actually leave the intended WAN interface.
- The provider process cannot access or modify unrelated configuration; token/request handling remains protected while running under the dedicated identity.
- Teardown removes only the package-owned chain and identity resources, including after firewall reload or interrupted startup.

If any check fails or the installed PassWall build differs, keep provider transport blocked. Do not replace this with a broad root-UID exemption, a guessed `SO_MARK`, a direct `curl` call, or a blanket PassWall configuration change.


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

## Provisional control-plane implementation direction (2026-12-09)

The user requested that implementation proceed on the working assumption that the target's complete socket mark `SO_MARK=0xff` is usable. This is a planning assumption only; it does not convert the earlier route lookup or the failed Lua `nixio` option probe into runtime evidence.

The next implementation should use a package-owned per-socket marking helper for the provider transport, rather than a broad UID exemption or a PassWall configuration change:

- The helper must apply `setsockopt(SOL_SOCKET, SO_MARK, 0xff)` to every IPv4/IPv6 socket created by the dedicated hide.me provider transport process before bind/connect. If setting the mark fails for any network socket, socket creation must fail closed.
- Scope the helper to provider API and selected-server HTTPS transport only. Do not export it globally, apply it to the LuCI process, OpenRung, PassWall, or unrelated system services.
- The existing `provider-api` is not yet converted: it currently requires `passwall.@global[0].localhost_proxy=1` and invokes curl with `--proxy`. Do not simply delete `--proxy`; transparent PassWall output interception can still catch ordinary curl traffic.
- DNS is a separate part of the control plane. A marked curl socket that asks local dnsmasq to resolve a hostname does not automatically mark dnsmasq's separately-created upstream socket. Before removing the PassWall SOCKS dependency, implement a resolver path that sends DNS queries directly to an explicitly selected non-loopback upstream using its own `SO_MARK=0xff` socket, then pin the returned address with curl `--resolve`. If no usable non-loopback upstream is available, abort rather than silently falling back to the system resolver.
- Keep the service disabled until the helper and resolver are packaged, the exact mark can be read back from a disposable socket, PassWall's exact `0x000000ff` return counters increment, and packet capture confirms the API and WireGuard endpoint traffic exits the intended WAN interface.
- Do not enable IPv6 until the target has a usable IPv6 WAN route and the same marked-DNS, nftables, and packet-capture checks pass.

This direction preserves the existing fail-closed release gate. It does not claim that the provider bypass, VPN tunnel, kill switch, or SOCKS5 dataplane is implemented.


## First isolated dataplane implementation (not activated)

The branch now contains a dedicated dataplane-start / dataplane-stop pair. The start helper:

- Refuses a pre-existing interface, nftables table, routing table contents, or policy-rule priority.
- Installs the inet hideme output guard before route or interface creation. Only packets carrying the exact 0x484d data mark are rejected when their output interface is not hideme0.
- Installs IPv4 and IPv6 policy rules at priority 10426 and terminal unreachable default routes in table 226 before creating the interface.
- Converts only validated WireGuard peer fields into wg setconf syntax and sets the WireGuard outer socket mark to 0x484e.
- Configures only the provider IPv4 tunnel address and IPv4 tunnel default route. The marked IPv6 table remains unreachable.
- On partial failure, removes a partially-created interface but deliberately retains the kill switch and fail-closed policy state.

The stop helper refuses to tear down the dataplane while the SOCKS PID is alive. It removes the interface and policy state before deleting the package-owned nftables table. It never flushes unrelated firewall state.

This is an implementation milestone, not activation or runtime certification. The init script continues to refuse service startup. The provider control-plane mark 0xff and outer WireGuard mark 0x484e still require real target nftables-counter and WAN packet-capture evidence; the current mock test cannot establish that. The target LXC3 also remains IPv6-disabled for this service.
