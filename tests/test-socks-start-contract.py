#!/usr/bin/env python3
"""Host-side contract tests for the fail-closed sing-box SOCKS launcher."""
from pathlib import Path
import json, os, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
START = ROOT / "root/usr/libexec/hideme/socks-start"

def executable(path, body):
    path.write_text(body)
    path.chmod(0o755)

with tempfile.TemporaryDirectory(prefix="hideme-socks-") as td:
    root = Path(td)
    bindir = root / "bin"
    bindir.mkdir()
    rundir = root / "run/hideme"
    rundir.mkdir(parents=True)
    log = root / "commands.log"
    env = os.environ.copy()
    env.update(PATH=f"{bindir}:/usr/bin:/bin", TEST_LOG=str(log), TEST_STATE=str(root), HIDEME_SING_BOX=str(bindir / "sing-box"), HIDEME_RUNDIR=str(rundir))

    executable(bindir / "id", "#!/bin/sh\necho 0\n")
    executable(bindir / "ip", r'''#!/bin/sh
echo "ip $*" >>"$TEST_LOG"
case "$*" in
 "link show dev hideme0") exit 0 ;;
 "-4 rule show") echo "10426: from all fwmark 0x484d/0xffffffff lookup 226" ;;
 "-6 rule show") echo "10426: from all fwmark 0x484d/0xffffffff lookup 226" ;;
 "-4 route show table 226") echo "default dev hideme0 metric 10" ;;
 "-6 route show table 226") echo "unreachable default metric 42760" ;;
 *) exit 2 ;;
esac
''')
    executable(bindir / "wg", r'''#!/bin/sh
echo "wg $*" >>"$TEST_LOG"
case "$*" in
 "show hideme0 fwmark") echo 0x000000ff ;;
 "show hideme0 latest-handshakes")
   [ "${TEST_NO_HANDSHAKE:-0}" = "1" ] && exit 0
   echo "peer-public-key $(date +%s)"
   ;;
 *) exit 2 ;;
esac
''')
    executable(bindir / "nft", r'''#!/bin/sh
echo "nft $*" >>"$TEST_LOG"
[ "$*" = "list chain inet hideme output" ] || exit 2
echo 'table inet hideme { chain output { meta mark 0x484d oifname != "hideme0" counter reject } }'
''')
    executable(bindir / "sing-box", r'''#!/bin/sh
echo "sing-box $*" >>"$TEST_LOG"
[ "$1" = "check" ] && [ "$2" = "-c" ] || exit 2
python3 - "$3" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    cfg=json.load(f)
assert cfg["inbounds"][0]["listen"] == "127.0.0.1"
assert cfg["inbounds"][0]["listen_port"] == 44026
assert cfg["inbounds"][0]["udp"] is True
assert cfg["outbounds"][0]["routing_mark"] == 0x484d
assert cfg["route"]["final"] == "hideme-wg-out"
PY
''')

    result = subprocess.run([str(START), "--check-only"], env=env, text=True, capture_output=True)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert "socks_listen=127.0.0.1:44026" in result.stdout
    assert "socks_udp=enabled" in result.stdout
    config = json.loads((rundir / "sing-box.json").read_text())
    assert config["outbounds"][0]["routing_mark"] == 18509
    assert (rundir / "sing-box.json").stat().st_mode & 0o777 == 0o600
    assert "wireguard_handshake=recent" in result.stdout

    # A configured interface without a recent peer handshake must never
    # produce a SOCKS config or listener.
    (rundir / "sing-box.json").unlink(missing_ok=True)
    no_handshake_env = env.copy()
    no_handshake_env.update(TEST_NO_HANDSHAKE="1", HIDEME_HANDSHAKE_WAIT="0")
    no_handshake = subprocess.run([str(START), "--check-only"], env=no_handshake_env, text=True, capture_output=True)
    assert no_handshake.returncode != 0 and "wireguard_handshake_not_ready" in no_handshake.stderr
    assert not (rundir / "sing-box.json").exists()

    # A missing kill switch must block config creation and listener startup.
    (rundir / "sing-box.json").unlink(missing_ok=True)
    nft = bindir / "nft"
    executable(nft, '#!/bin/sh\necho "nft $*" >>"$TEST_LOG"\nexit 1\n')
    blocked = subprocess.run([str(START), "--check-only"], env=env, text=True, capture_output=True)
    assert blocked.returncode != 0 and "kill_switch_rule_missing" in blocked.stderr
    assert not (rundir / "sing-box.json").exists()

print("sing-box SOCKS5 fail-closed launcher contract: PASS")
print("Live SOCKS TCP/UDP, kernel routing, and WAN leak tests remain outstanding.")
