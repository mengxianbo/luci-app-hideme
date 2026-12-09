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

The upstream PassWall source snapshot inspected during development uses an output-chain exemption matching the low byte of the packet mark (for example, nftables `meta mark and 0xff == 0xff`; the iptables implementation uses the equivalent `0xff/0xff` match). This is not a general guarantee for every installed PassWall release or local patch set.

Consequences for this package:

- The configured package mark `0x484d` does **not** match that stock low-byte exemption (`0x4d` is not `0xff`).
- Do not assume that setting `0x484d`, removing curl's SOCKS proxy, or resolving the provider hostname directly bypasses PassWall.
- A possible exemption mark must be applied before PassWall's output interception and verified against the actual installed nftables/iptables rules. It must not collide with an unrelated policy-routing mark.
- Even if PassWall interception is bypassed, a separate routing check must prove that API and WireGuard endpoint packets leave through the intended WAN path, not through hide.me's own tunnel or another proxy.
- No control-plane bypass is implemented or certified yet. Keep the service disabled until a dedicated socket/identity marking design is implemented and tested on the supported OpenWrt/PassWall combination.

Acceptance evidence must include the actual installed PassWall version, `nft list ruleset` (or the active iptables-save output), the mark observed on a test socket, policy-rule lookup for both address families, and packet capture proving the provider API/WireGuard endpoint traffic exits WAN directly.

## Candidate design for a narrowly scoped control-plane exemption (not implemented)

The current upstream PassWall source inspected for this review creates its output route/mangle base chain at priority `mangle - 1` and returns packets whose low mark byte is `0xff` from its output interception chain. The package's existing `0x484d` mark is not an exemption.

A candidate to test on the target image is a dedicated unprivileged service identity for provider API requests, with a package-owned nftables output base chain that matches only that identity and sets the low mark byte to `0xff` at a priority strictly earlier than the installed PassWall output chain. This would let the installed PassWall exemption rule see the mark without editing PassWall UCI or its files.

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
