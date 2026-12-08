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
