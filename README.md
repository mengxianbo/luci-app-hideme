# luci-app-hideme

Independent hide.me VPN manager and loopback SOCKS5 provider for OpenWrt 24.10.x (x86_64 first).

## Confirmed user requirements

- Support hide.me Free accounts through hide.me's dynamic WireGuard client flow.
- Expose a local SOCKS5 endpoint at **127.0.0.1:44026** for PassWall.
- Keep the tunnel and its routing isolated from the router's main default route.
- Force SOCKS5 relay traffic through the hide.me WireGuard tunnel only.
- Fail closed when the tunnel or policy-routing protection is unavailable.
- Keep hide.me control-plane traffic outside PassWall to prevent proxy loops.
- Do not change LAN DHCP, global DNS, PassWall, OpenRung, or the system default route.

## Verified provider behavior

hide.me documents that Free accounts can use its dynamic WireGuard implementation through its VPN clients, while static WireGuard configuration files are Premium-only. The official OpenWrt community client obtains an access token, refreshes it when possible, and fetches server locations.

**Important:** the upstream OpenWrt protocol implementation installs split-default routes (0.0.0.0/1, 128.0.0.0/1, and IPv6 equivalents). It is therefore not safe to install that protocol unchanged for this project. We will reuse/adapt only the provider authentication and WireGuard configuration flow, then implement a dedicated policy-routing table and a separate SOCKS5 service.

## Fixed local proxy endpoint

| Setting | Value |
| --- | --- |
| Protocol | SOCKS5 |
| Listen address | 127.0.0.1 |
| Listen port | 44026 |

The listener must never bind to LAN or WAN addresses.

## Development status

The repository was empty when development began. Initial project metadata and architecture specifications have been committed. This is **not yet a working VPN client or SOCKS5 proxy**, and no installable IPK is available yet.

### Implementation stages

1. Audit upstream hide.me OpenWrt and Linux client flows, Free-plan behavior, API/TLS requirements, and license obligations.
2. Adapt dynamic authentication and server allocation without importing upstream default-route behavior.
3. Implement isolated WireGuard lifecycle, policy routing, and firewall fail-closed protections.
4. Implement the loopback-only SOCKS5 service and bind its outbound sockets to the tunnel routing policy.
5. Add LuCI configuration, status, server selection, reconnect, and safe logs.
6. Build and test OpenWrt 24.10.x IPK, including tunnel-down, reboot, DNS, IPv4/IPv6, WAN-leak, and PassWall-loop tests.

## Security constraints

- Never log passwords, access tokens, private keys, or full authorization responses.
- Do not silently fall back to WAN.
- Do not alter the main default route or global DNS/DHCP settings.
- Scope every firewall/routing rule to this package and remove only package-owned rules.
- Do not redistribute provider assets outside the permissions of their license.

## Runtime compatibility

The LuCI control-plane IPK no longer hard-depends on `kmod-wireguard` or `wireguard-tools`, because kernel modules are firmware-ABI-specific and PVE LXC shares the host kernel. A runtime probe now checks for the `wg` userspace tool and the ability to create a WireGuard interface. Physical/QEMU guests require a matching local kernel module; PVE LXC requires WireGuard on the host plus sufficient container network capabilities. The LXC-safe userspace-tools package and complete VPN dataplane are still pending; service startup remains fail-closed. See [runtime compatibility](docs/runtime-compatibility.md).

## Target

OpenWrt 24.10.x, LuCI (ucode), x86_64 initially. Intended execution models: physical x86_64, PVE QEMU/KVM guests, and PVE LXC (using the host kernel WireGuard implementation). See [runtime compatibility](docs/runtime-compatibility.md).