# luci-app-hideme

Independent hide.me VPN manager for OpenWrt 24.10.x (x86_64 target first).

## Confirmed architecture

- hide.me account authentication and dynamic WireGuard configuration are handled by this plugin.
- A dedicated WireGuard tunnel is used only as the transport for the local proxy.
- The plugin exposes a local SOCKS5 endpoint at **127.0.0.1:44026** for PassWall.
- The endpoint must fail closed: when the VPN tunnel or its routing protection is unavailable, SOCKS5 must not relay traffic over the ordinary WAN.
- hide.me control-plane traffic must bypass PassWall to prevent proxy loops.
- The plugin must not replace the system default route or change LAN DHCP/DNS settings.
- Existing PassWall and OpenRung configuration must remain untouched.

## Development status

This repository was empty when development began. This commit establishes the project specification only. It is **not yet a working VPN client or SOCKS5 proxy**.

Implementation is staged:

1. Verify hide.me's current official OpenWrt client, free-plan eligibility, authentication flow, terms, and redistribution/licensing requirements.
2. Implement isolated WireGuard lifecycle and policy routing without changing the main routing table.
3. Implement a loopback-only SOCKS5 service whose outbound sockets are forced through the tunnel and blocked from WAN fallback.
4. Add LuCI configuration/status/logging and PassWall usage documentation.
5. Build and test an OpenWrt 24.10.x IPK, including tunnel-down, reboot, DNS, IPv4/IPv6, and proxy-loop tests.

## Fixed local proxy endpoint

| Setting | Value |
| --- | --- |
| Protocol | SOCKS5 |
| Listen address | 127.0.0.1 |
| Listen port | 44026 |

No public/LAN listener is intended.

## Safety and compatibility constraints

- Never write credentials, access tokens, private keys, or full authorization responses to logs.
- Do not silently fall back to WAN if the VPN is unavailable.
- Do not modify PassWall, OpenRung, dnsmasq, DHCP, or the system default route.
- Do not claim free-plan support until the official authentication and server-allocation flow has been verified against current hide.me behavior.
- Do not bundle or redistribute hide.me proprietary components without confirming their license permits it.

## Target

OpenWrt 24.10.x, LuCI (ucode), x86_64 initially. Other architectures are out of scope until requested.
