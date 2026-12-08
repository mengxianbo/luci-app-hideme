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