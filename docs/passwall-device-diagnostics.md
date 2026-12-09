# PassWall target-device diagnostics

Run this on the actual OpenWrt device where `luci-app-hideme` will be used:

```sh
sh scripts/collect-passwall-diagnostics.sh
```

The script is read-only. It does not change UCI, firewall rules, routes, DNS, interfaces, or services. It collects:

- Installed PassWall package versions and only the few relevant non-secret UCI switches/ports
- nftables output-chain/mark rules and relevant iptables output/mangle rules
- IPv4/IPv6 policy rules and routing tables
- Kernel, architecture, and interface state

Review the output before sharing it. It may contain public IP addresses, interface names, and private LAN addresses. Do not add passwords, tokens, full UCI dumps, or provider credentials.

## Why this is required

The upstream PassWall source's low-byte mark exemption is only a hypothesis until compared with the actual target firmware. The hide.me control-plane bypass must be designed against the installed PassWall build, firewall backend, chain priorities, mark masks, and active policy-routing consumers. Do not implement a guessed mark or install a broad root-UID exemption.
