# Runtime architecture and security invariants

## Traffic paths

1. The hide.me authentication/control-plane client obtains the provider-approved dynamic WireGuard configuration.
2. The WireGuard transport endpoint is reached through the ordinary WAN using an explicit bypass path, never through PassWall.
3. A dedicated policy-routing table is used only for the SOCKS5 process' outbound traffic.
4. The SOCKS5 listener binds exclusively to 127.0.0.1:44026.
5. The SOCKS5 process' outbound traffic is marked and routed through the dedicated WireGuard interface.

## Fail-closed requirements

The implementation is not acceptable unless all of these are true:

- SOCKS5 outbound traffic cannot use the main routing table as a fallback.
- Tunnel-down, route-removal, firewall reload, or daemon restart cannot create a WAN leak window.
- The listener is stopped or rejects new relay requests whenever tunnel health or policy-routing validation fails.
- IPv4 and IPv6 are both considered. Unsupported address families must be explicitly blocked rather than accidentally bypassed.
- DNS requests made by proxied clients must follow the tunnel policy. The plugin must not rewrite the router's global DNS configuration.

## Isolation requirements

- No replacement of the main default route.
- No edits to LAN DHCP or dnsmasq configuration.
- No edits to PassWall or OpenRung configuration.
- No automatic firewall-wide redirect or LAN-wide VPN policy.
- All rules created by this package must be uniquely named, scoped to the plugin, and removed on stop/uninstall.

## Design note

The SOCKS5 listener itself is not a VPN. The security boundary is the routing/firewall policy applied to its outbound sockets. A loopback listener alone does not guarantee that its traffic exits through hide.me.
