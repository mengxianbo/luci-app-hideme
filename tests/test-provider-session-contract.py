#!/usr/bin/env python3
"""Static contract for private provider session persistence and release."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
connect = (root / "root/usr/libexec/hideme/provider-connect").read_text()
disconnect = (root / "root/usr/libexec/hideme/provider-disconnect").read_text()
api = (root / "root/usr/libexec/hideme/provider-api").read_text()

for token in (
    'str(obj.sessionToken)',
    'fields[10]:match("^[A-Za-z0-9._~+/=-]+$")',
    'if #t ~= 10 then os.exit(2) end',
    'session_tmp="$(mktemp "$RUNDIR/.session.state.XXXXXX")" || fail "provider_session_state_write_failed"',
    '[ ! -e "$RUNDIR/session.state" ] || fail "provider_session_already_active"',
    'CONNECT_OK=0',
    'if [ "$CONNECT_OK" -ne 1 ]; then',
    'CONNECT_OK=1',
    'HIDEME_RESOLVED_IP_FILE="$work/server-api-ip"',
    'api_ip="$(sed -n \'1p\' "$work/server-api-ip" 2>/dev/null || true)"',
    'chmod 600 "$session_tmp"',
    'mv -f "$session_tmp" "$RUNDIR/session.state"',
    '"$SERVER" "$HOST" "$api_ip" "432"',
):
    assert token in connect, f"missing secure session persistence contract: {token}"

for token in (
    'STATE="$RUNDIR/session.state"',
    'sessionToken=token',
    'server-post-status-pinned "$server" disconnect "$api_ip"',
    '2[0-9][0-9]) rm -f "$STATE"; echo "ok=provider_session_released"',
):
    assert token in disconnect, f"missing provider release contract: {token}"

assert disconnect.index('server-post-status-pinned "$server" disconnect "$api_ip"') < disconnect.index('2[0-9][0-9]) rm -f "$STATE"')
assert 'rm -f "$STATE"' not in disconnect.split('if ! "$API"', 1)[1].split('status="$(', 1)[0]
assert 'server-post-status-pinned)' in api
assert '[ "$3" = "disconnect" ]' in api
assert 'marked_curl_address "$host" 432 "$pinned_ip"' in api
assert 'HIDEME_RESOLVED_IP_FILE' in api
assert '--resolve "$host:$port:$address"' in api
print("provider session persistence/release contract: PASS")
print("Live provider release transaction remains unverified without account access.")
