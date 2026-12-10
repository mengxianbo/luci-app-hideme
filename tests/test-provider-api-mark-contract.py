#!/usr/bin/env python3
"""Contract test: provider API DNS and HTTPS sockets must use the private mark."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
api = (root / "root/usr/libexec/hideme/provider-api").read_text()
resolver = (root / "native/hideme-dns-resolve.c").read_text()
dataplane = (root / "root/usr/libexec/hideme/dataplane-start").read_text()

for required in (
    'MARK_LIB="/usr/lib/hideme/libhideme-mark.so"',
    'MARK_CHECK="/usr/libexec/hideme/mark-check"',
    'DNS_RESOLVE="/usr/libexec/hideme/dns-resolve"',
    'LD_PRELOAD="$MARK_LIB" "$MARK_CHECK"',
    'marked_curl()',
    '"$DNS_RESOLVE" "$host" 1.1.1.1',
    '"$DNS_RESOLVE" "$host" 8.8.8.8',
    '--resolve "$host:$port:$address"',
    'LD_PRELOAD="$MARK_LIB" "$CURL"',
):
    assert required in api, f"missing provider SO_MARK integration: {required}"

for required in (
    '#define CONTROL_MARK 0x000000ffU',
    'setsockopt(fd, SOL_SOCKET, SO_MARK',
    'sendto(fd, query, qlen',
    'inet_pton(AF_INET, argv[2]',
):
    assert required in resolver, f"missing marked DNS implementation: {required}"

assert 'OUTER_MARK="0x000000ff"' in dataplane
assert 'meta mark 0x0*ff(/0xffffffff)? return' in dataplane
assert 'FwMark=0x000000ff' in dataplane
assert "passwall_proxy" not in api
assert "--proxy" not in api
assert "socks5h://" not in api
assert "--noproxy '*'" in api
assert "HTTP_PROXY=" in api and "ALL_PROXY=" in api
assert api.count('marked_curl "$API_HOST" 443') == 1
assert api.count('marked_curl "$host" 432') == 2

for line in api.splitlines():
    stripped = line.strip()
    if stripped.startswith('"$CURL"'):
        raise AssertionError(f"unmarked curl invocation: {line}")

print("provider API marked DNS + HTTPS bypass contract: PASS")
print("Target-LXC DNS nftables counters and live provider access remain separate gates.")
