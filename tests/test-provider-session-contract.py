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
    'session_tmp="$RUNDIR/.session.state.$$"',
    'chmod 600 "$session_tmp"',
    'mv -f "$session_tmp" "$RUNDIR/session.state"',
    '"432" "$(sed -n \'10p\' "$work/metadata")"',
):
    assert token in connect, f"missing secure session persistence contract: {token}"

for token in (
    'STATE="$RUNDIR/session.state"',
    'sessionToken=token',
    'server-post-status-pinned "$server" disconnect "$endpoint_ip"',
    'rm -f "$STATE"',
    '2[0-9][0-9]) echo "ok=provider_session_released"',
):
    assert token in disconnect, f"missing provider release contract: {token}"

assert 'server-post-status-pinned)' in api
assert '[ "$3" = "disconnect" ]' in api
assert 'marked_curl_address "$host" 432 "$pinned_ip"' in api
assert '--resolve "$host:$port:$address"' in api
assert "session_token" not in disconnect.split('echo "ok=provider_session_released"')[0].split('echo "error=')[0]
print("provider session persistence/release contract: PASS")
print("Live provider release transaction remains unverified without account access.")
