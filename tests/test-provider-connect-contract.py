#!/usr/bin/env python3
"""Static safety contract for the provider negotiation adapter."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "root/usr/libexec/hideme/provider-connect").read_text()
required = [
    "Address=%s,%s",
    "Table=off",
    "AllowedIPs=0.0.0.0/0,::/0",
    "chmod 600 \"$wgconf\"",
    "endpoint_ip=\"$(sed -n '4p' \"$work/metadata\")\"",
    '[ -n "$endpoint_ip" ] || fail "provider_endpoint_missing"',
    "unset private_key public_key",
    "local function ipv4(s)",
    "local function ipv6(s)",
    "local function cidr(s, family)",
    "not cidr(t[6], 4) or not cidr(t[7], 6)",
    "provider_address_invalid",
    'if #keep > 9 and keep:sub(-9) == "000000000" then keep = keep:sub(1, -10) end',
    "keepn > 65535",
    "sessionToken",
]
for item in required:
    assert item in source, f"missing required safety contract: {item}"

# Provider negotiation must not activate interfaces or mutate host routing.
for forbidden in ("wg-quick up", "ip route add", "ip route get", "ip rule add",
                  "uci set network", "uci commit network",
                  "resolv.conf", "uci set dhcp"):
    assert forbidden not in source, f"provider negotiation must not perform: {forbidden}"

api = (ROOT / "root/usr/libexec/hideme/provider-api").read_text()
# This is an explicit known blocker until the control-plane bypass layer exists.
assert '--proxy "$(passwall_proxy)"' in api, (
    "provider transport changed: re-audit control-plane routing before enabling"
)
print("provider adapter static safety contract: PASS")
print("control-plane PassWall dependency: KNOWN BLOCKER (service must remain disabled)")
