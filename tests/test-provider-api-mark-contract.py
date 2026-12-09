#!/usr/bin/env python3
"""Contract test: provider API traffic must use the private SO_MARK bypass."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
api = (root / "root/usr/libexec/hideme/provider-api").read_text()

for required in (
    'MARK_LIB="/usr/lib/hideme/libhideme-mark.so"',
    'MARK_CHECK="/usr/libexec/hideme/mark-check"',
    'LD_PRELOAD="$MARK_LIB" "$MARK_CHECK"',
    'marked_curl()',
    'LD_PRELOAD="$MARK_LIB" "$CURL" --noproxy',
):
    assert required in api, f"missing provider SO_MARK integration: {required}"

assert "passwall_proxy" not in api
assert "--proxy" not in api
assert "socks5h://" not in api
assert "--noproxy '*'" in api
assert "HTTP_PROXY=" in api and "ALL_PROXY=" in api

# All HTTP requests must pass through the marked wrapper. Direct curl calls
# are permitted only for local version/help capability probes under preload.
for line in api.splitlines():
    stripped = line.strip()
    if stripped.startswith('"$CURL"'):
        raise AssertionError(f"unmarked curl invocation: {line}")
    if stripped.startswith("marked_curl "):
        continue

assert api.count("marked_curl --silent") == 3
assert api.count("check_curl") >= 3
print("provider API SO_MARK bypass contract: PASS")
print("Live nftables counters, packet capture and target-LXC socket tests remain required.")
