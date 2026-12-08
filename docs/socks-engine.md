# SOCKS engine evaluation

Status: candidate selected for prototyping; not yet locked as a package dependency.

## Candidate: sing-box

The current candidate is sing-box because its Linux dial fields expose `routing_mark`, allowing the SOCKS outbound dialer to set a dedicated netfilter mark. Its SOCKS inbound supports SOCKS4/4a/5 and can be configured to listen on the fixed loopback endpoint.

References:

- SOCKS inbound: https://sing-box.sagernet.org/configuration/inbound/socks/
- Shared dial fields (`routing_mark`): https://sing-box.sagernet.org/configuration/shared/dial/
- Listen fields: https://sing-box.sagernet.org/configuration/shared/listen/

## Required prototype behavior

- Listen only on `127.0.0.1:44026`.
- Configure the outbound socket mark to a package-reserved value.
- Route only that mark through the hide.me-specific policy table.
- Ensure both IPv4 and IPv6 policy lookups have an unreachable/blackhole terminal path when the WireGuard route is missing; never fall through to the main table.
- Ensure the WireGuard endpoint and hide.me API control traffic use a separate unmarked control-plane path that bypasses PassWall.
- Validate SOCKS5 TCP CONNECT and UDP ASSOCIATE independently. Do not assume UDP works merely because the SOCKS inbound exists.
- Confirm the exact sing-box build and package source are compatible with the target OpenWrt 24.10.8 image.

## Packaging decision

Do not add `+sing-box` to the LuCI package dependency list until the target feed/package source is confirmed. The OpenWrt 24.10 package ecosystem can vary by custom firmware feed. The final IPK must either declare a resolvable dependency or ship a separately licensed and reproducibly built companion package.

## Security note

A routing mark alone is not a kill switch. The service must also install and verify scoped firewall protections and policy rules before opening the listener. On any failed preflight, it must refuse to start.
