# SOCKS engine implementation

Status: sing-box launcher implemented in the development branch; service lifecycle and live data-plane acceptance are still pending.

## Engine and package source

The OpenWrt 24.10 packages feed provides sing-box 1.12.22 for this target branch. The LuCI package now declares `+sing-box` instead of assuming the binary is preinstalled. The package remains a separate dependency, supplied by the configured OpenWrt packages feed.

## Implemented launcher

`root/usr/libexec/hideme/socks-start` now:
- Binds only to `127.0.0.1:44026`.
- Enables SOCKS UDP ASSOCIATE as well as TCP CONNECT.
- Uses the sing-box direct outbound with `routing_mark: 18509` (hex `0x484d`), matching the dedicated hide.me policy rule.
- Requires the WireGuard interface, exact outer mark readback, IPv4/IPv6 policy rules, IPv4 tunnel route, IPv6 terminal-unreachable route, and package-owned nftables kill-switch rule before writing the config.
- Writes the config root-only with mode 0600, runs `sing-box check`, and only then starts the engine.
- Supports `--check-only` for CI contract testing; normal invocation execs sing-box under the caller's service supervisor.

## Remaining integration gates

- The init script is not yet wired to invoke provider-connect, dataplane-start, socks-start, and their reverse-order teardown atomically.
- The stop path must stop and confirm the sing-box process before dataplane-stop removes the kill switch.
- Provider session release must occur after local safety teardown and use the saved endpoint/session token.
- Live SOCKS5 TCP CONNECT and UDP ASSOCIATE tests have not yet run on OpenWrt.
- The target device must prove packets with mark `0x484d` route through `hideme0`, and that tunnel loss cannot leak to WAN.
- IPv6 remains blocked for the current target until a usable IPv6 WAN route and full leak acceptance are demonstrated.

A successful host contract test or IPK build does not certify live VPN service. Keep the init script fail-closed until lifecycle integration and target-device acceptance are complete.
