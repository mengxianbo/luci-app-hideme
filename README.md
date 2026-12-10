# luci-app-hideme

Independent hide.me VPN manager and loopback SOCKS5 provider for OpenWrt 24.10.x, with runtime compatibility across physical OpenWrt, QEMU/KVM, and PVE LXC.

## Confirmed requirements

- Support hide.me Free accounts through hide.me's dynamic WireGuard client flow.
- Expose a local SOCKS5 endpoint at **127.0.0.1:44026** for PassWall.
- Keep tunnel routing isolated from the router's main default route.
- Force SOCKS5 relay traffic through the hide.me WireGuard tunnel only.
- Fail closed when tunnel or policy-routing protection is unavailable.
- Send hide.me control-plane requests directly over the WAN with the dedicated `SO_MARK=0x000000ff` exemption; do not use PassWall's local SOCKS proxy. The exemption must be verified against the target device's exact PassWall rules before service activation.
- Do not change LAN DHCP, global DNS, PassWall, OpenRung, or the system default route.

## Runtime WireGuard compatibility

The plugin declares `wireguard-tools` as an automatic package dependency, so users do not install it separately. A mandatory runtime preparation path detects physical, QEMU/KVM, and PVE LXC environments and prepares kernel prerequisites according to the actual runtime. If the userspace tool is unexpectedly missing, the helper attempts a package-feed repair:

- Physical and QEMU/KVM: compare the candidate `kmod-wireguard` package's declared kernel dependency with the exact installed OpenWrt `kernel` package version before installation. opkg performs a second dependency check. No force flags or ABI bypasses are used.
- PVE LXC: never install or load a kernel module inside the container. Install only `wireguard-tools`; use the PVE host kernel and require the container to pass a real interface create/delete probe.
- All environments: require the `wg` utility and successful creation/deletion of a temporary WireGuard interface. Any missing package metadata, ABI mismatch, missing host capability, or failed probe blocks service startup.

See [runtime compatibility](docs/runtime-compatibility.md).

## Chinese LuCI management interface

The plugin provides a Simplified Chinese LuCI page for account login, runtime status, automatic WireGuard preparation, service settings, and the fixed PassWall SOCKS5 endpoint. Normal operation and environment checks are performed through the browser RPC interface; users do not need SSH or terminal commands. The page clearly reports that the VPN service is not ready until the isolated dataplane and kill-switch implementation is certified.

## Fixed local proxy endpoint

| Setting | Value |
| --- | --- |
| Protocol | SOCKS5 |
| Listen address | 127.0.0.1 |
| Listen port | 44026 |

The listener must never bind to LAN or WAN addresses.

## Security constraints

- Never log passwords, access tokens, private keys, or full authorization responses.
- Do not silently fall back to WAN.
- Do not alter the main default route or global DNS/DHCP settings.
- Scope every firewall/routing rule to this package and remove only package-owned rules.
- Do not redistribute provider assets outside the permissions of their license.

## Development status

The runtime compatibility preparation is implemented as a guarded prerequisite layer. It does not by itself constitute a working VPN client or SOCKS5 proxy. Provider lifecycle, isolated policy routing, kill switch, SOCKS5 data plane, and end-to-end leak tests must all be completed before service activation can be considered production-ready.
