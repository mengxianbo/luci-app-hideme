# PassWall integration

After the plugin is implemented and its health check reports **Ready**, add a SOCKS node in PassWall:

- Type/protocol: SOCKS (SOCKS5)
- Address: 127.0.0.1
- Port: 44026
- Username/password: leave empty unless a later implementation explicitly adds local authentication

Do not configure this node before the local proxy is running. The plugin must bind only to loopback and must not expose the SOCKS service on LAN/WAN.

PassWall compatibility must be tested against the exact PassWall build in the target firmware. In particular, verify that hide.me's own control-plane requests bypass PassWall and that SOCKS relay traffic is not sent back into PassWall.
