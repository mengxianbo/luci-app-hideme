#!/bin/sh
# Read-only PassWall/firewall diagnostics for hide.me integration.
# This script MUST NOT change UCI, firewall, routes, interfaces, or services.
set -u

section() { printf '\n===== %s =====\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }

section "System"
if have ubus; then
  ubus call system board 2>/dev/null | sed -n '1,80p'
fi
printf 'kernel_release='
uname -r 2>/dev/null || true
printf 'architecture='
uname -m 2>/dev/null || true

section "Installed PassWall packages"
if have opkg; then
  opkg list-installed 2>/dev/null | grep -iE '^(passwall|luci-app-passwall|passwall2)( |$)' || true
  printf '\n[PassWall UCI values only; no credentials/config dump]\n'
  for key in \
    'passwall.@global[0].enabled' \
    'passwall.@global[0].localhost_proxy' \
    'passwall.@global[0].tcp_node_socks_port' \
    'passwall.@global[0].udp_node_socks_port'
  do
    value="$(uci -q get "$key" 2>/dev/null || true)"
    [ -n "$value" ] && printf '%s=%s\n' "$key" "$value"
  done
else
  echo "opkg unavailable"
fi

section "Firewall backend and service"
for svc in firewall fw4; do
  if [ -x "/etc/init.d/$svc" ]; then
    /etc/init.d/"$svc" enabled >/dev/null 2>&1 && echo "$svc=enabled" || echo "$svc=not-enabled"
  fi
done
if have nft; then
  nft --version 2>&1
  echo "--- nft output-chain and mark rules (with nearby chain context) ---"
  nft -a list ruleset 2>/dev/null | grep -niE -B 5 -A 8 'hook output|meta mark|ct mark|mark set|tproxy|redirect|jump .*output|goto .*output' | head -n 500 || true
else
  echo "nft command unavailable"
fi

section "iptables output/mangle rules"
if have iptables-save; then
  iptables-save -t mangle 2>/dev/null | grep -niE -B 4 -A 6 'OUTPUT|MARK|mark|RETURN|TPROXY|REDIRECT|PASSWALL' | head -n 350 || true
  echo "--- iptables nat output rules ---"
  iptables-save -t nat 2>/dev/null | grep -niE -B 4 -A 6 'OUTPUT|MARK|REDIRECT|TPROXY|PASSWALL' | head -n 250 || true
else
  echo "iptables-save unavailable"
fi
if have ip6tables-save; then
  echo "--- ip6tables mangle output rules ---"
  ip6tables-save -t mangle 2>/dev/null | grep -niE -B 4 -A 6 'OUTPUT|MARK|mark|RETURN|TPROXY|REDIRECT|PASSWALL' | head -n 250 || true
fi

section "Policy rules"
if have ip; then
  echo "--- IPv4 ---"
  ip -4 rule show 2>&1
  echo "--- IPv6 ---"
  ip -6 rule show 2>&1
else
  echo "ip command unavailable"
fi

section "Routing tables"
if have ip; then
  echo "--- IPv4 all tables ---"
  ip -4 route show table all 2>&1 | head -n 250
  echo "--- IPv6 all tables ---"
  ip -6 route show table all 2>&1 | head -n 250
fi

section "Interfaces"
if have ip; then
  ip -brief link 2>&1 || ip link show 2>&1 | head -n 150
  ip -brief address 2>&1 || ip address show 2>&1 | head -n 200
fi

section "Diagnostic safety notice"
echo "Read-only collection only. No config, route, firewall, DNS, or service changes were made."
echo "Review output before sharing; it may contain public IPs, interface names, and local network addresses."
