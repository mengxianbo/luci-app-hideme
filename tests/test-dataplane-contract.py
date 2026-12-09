#!/usr/bin/env python3
"""Mocked ordering tests; no kernel or WAN runtime certification."""
from pathlib import Path
import os, subprocess, tempfile
ROOT=Path(__file__).resolve().parents[1]
START=ROOT/"root/usr/libexec/hideme/dataplane-start"
STOP=ROOT/"root/usr/libexec/hideme/dataplane-stop"
WGCONF="""[Interface]
PrivateKey=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=
Address=10.8.0.2/32,fd00::2/128
Table=off
[Peer]
PublicKey=BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB=
PresharedKey=CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC=
AllowedIPs=0.0.0.0/0,::/0
Endpoint=198.51.100.20:432
PersistentKeepalive=25
"""
def executable(path, body):
    path.write_text(body); path.chmod(0o755)
with tempfile.TemporaryDirectory(prefix="hideme-dp-") as td:
    root=Path(td); bindir=root/"bin"; bindir.mkdir()
    state=root/"state"; state.mkdir(); log=root/"commands.log"
    env=os.environ.copy(); env.update(PATH=f"{bindir}:/usr/bin:/bin",TEST_LOG=str(log),TEST_STATE=str(state))
    executable(bindir/"id","#!/bin/sh\necho 0\n")
    executable(bindir/"ip",r'''#!/bin/sh
echo "ip $*" >>"$TEST_LOG"
case "$*" in
 "-4 rule show") [ -f "$TEST_STATE/rule4" ] && echo "10426: fwmark 0x484d/0xffffffff lookup 226"; exit 0 ;;
 "-6 rule show") [ -f "$TEST_STATE/rule6" ] && echo "10426: fwmark 0x484d/0xffffffff lookup 226"; exit 0 ;;
 "-4 route show table 226") [ -f "$TEST_STATE/unreach4" ] && echo "unreachable default metric 42760"; [ -f "$TEST_STATE/tunnel4" ] && echo "default dev hideme0 metric 10"; exit 0 ;;
 "-6 route show table 226") [ -f "$TEST_STATE/unreach6" ] && echo "unreachable default metric 42760"; exit 0 ;;
 "link show dev hideme0") [ -f "$TEST_STATE/iface" ] ;;
 "link add dev hideme0 type wireguard") touch "$TEST_STATE/iface" ;;
 "link delete dev hideme0") rm -f "$TEST_STATE/iface" "$TEST_STATE/tunnel4" ;;
 "-4 route get 198.51.100.20 mark 0x484e") echo "198.51.100.20 via 192.0.2.1 dev eth4 src 192.0.2.2" ;;
 "-4 route add unreachable default metric 42760 table 226") touch "$TEST_STATE/unreach4" ;;
 "-6 route add unreachable default metric 42760 table 226") touch "$TEST_STATE/unreach6" ;;
 "-4 rule add priority 10426 fwmark 0x484d/0xffffffff lookup 226") touch "$TEST_STATE/rule4" ;;
 "-6 rule add priority 10426 fwmark 0x484d/0xffffffff lookup 226") touch "$TEST_STATE/rule6" ;;
 "-4 route add default dev hideme0 metric 10 table 226") touch "$TEST_STATE/tunnel4" ;;
 "-4 route del unreachable default metric 42760 table 226") rm -f "$TEST_STATE/unreach4" ;;
 "-6 route del unreachable default metric 42760 table 226") rm -f "$TEST_STATE/unreach6" ;;
 "-4 rule del priority 10426 fwmark 0x484d/0xffffffff lookup 226") rm -f "$TEST_STATE/rule4" ;;
 "-6 rule del priority 10426 fwmark 0x484d/0xffffffff lookup 226") rm -f "$TEST_STATE/rule6" ;;
 "link set mtu 1380 dev hideme0"|"link set up dev hideme0"|"address add "*) ;;
 *) exit 2 ;;
esac
''')
    executable(bindir/"wg",r'''#!/bin/sh
echo "wg $*" >>"$TEST_LOG"
case "$1" in setconf) cat "$3" >>"$TEST_LOG"; grep -q '^FwMark=0x484e
''')
    executable(bindir/"nft",r'''#!/bin/sh
echo "nft $*" >>"$TEST_LOG"
case "$1" in list) [ -f "$TEST_STATE/nft" ] ;; -f) cat >>"$TEST_LOG"; touch "$TEST_STATE/nft" ;; delete) rm -f "$TEST_STATE/nft" ;; *) exit 2 ;; esac
''')
    rundir=root/"run/hideme"; rundir.mkdir(parents=True)
    conf=rundir/"wireguard.conf"; conf.write_text(WGCONF); conf.chmod(0o600)
    staged=root/"dataplane-start"; staged.write_text(START.read_text().replace('WGCONF="/var/run/hideme/wireguard.conf"',f'RUNDIR="{rundir}"\nWGCONF="$RUNDIR/wireguard.conf"')); staged.chmod(0o755)
    staged_stop=root/"dataplane-stop"; staged_stop.write_text(STOP.read_text().replace('RUNDIR="/var/run/hideme"',f'RUNDIR="{rundir}"')); staged_stop.chmod(0o755)
    result=subprocess.run([str(staged)],env=env,text=True,capture_output=True)
    assert result.returncode==0,(result.stdout,result.stderr)
    assert "ipv4_dataplane=installed" in result.stdout and "ipv6_dataplane=blocked" in result.stdout
    lines=log.read_text().splitlines()
    nft_i=next(i for i,x in enumerate(lines) if x=="nft -f -")
    unreachable_i=next(i for i,x in enumerate(lines) if "route add unreachable default" in x)
    iface_i=next(i for i,x in enumerate(lines) if x=="ip link add dev hideme0 type wireguard")
    wg_i=next(i for i,x in enumerate(lines) if x.startswith("wg setconf hideme0"))
    tunnel_i=next(i for i,x in enumerate(lines) if "route add default dev hideme0" in x)
    assert nft_i<unreachable_i<iface_i<wg_i<tunnel_i
    assert any('meta mark 0x484d oifname != "hideme0" counter reject' in x for x in lines)
    assert any("FwMark=0x484e" in x for x in lines)
    pidfile=rundir/"socks.pid"; pidfile.write_text(str(os.getpid()))
    blocked=subprocess.run([str(staged_stop)],env=env,text=True,capture_output=True)
    assert blocked.returncode!=0 and "stop_socks_before_dataplane" in blocked.stderr
    pidfile.unlink()
    stopped=subprocess.run([str(staged_stop)],env=env,text=True,capture_output=True)
    assert stopped.returncode==0,(stopped.stdout,stopped.stderr)
    lines=log.read_text().splitlines()
    assert max(i for i,x in enumerate(lines) if x=="ip link delete dev hideme0") < max(i for i,x in enumerate(lines) if x=="nft delete table inet hideme")
    print("mocked dataplane activation/teardown ordering: PASS")
    print("Kernel WireGuard, nftables runtime, routing, and WAN leak tests remain outstanding.")
with tempfile.TemporaryDirectory(prefix="hideme-dp-v6-") as td:
    root=Path(td); bindir=root/"bin"; bindir.mkdir()
    executable(bindir/"id","#!/bin/sh\necho 0\n")
    log=root/"commands.log"
    for name in ("ip","wg","nft"): executable(bindir/name,'#!/bin/sh\necho called >>"$TEST_LOG"\nexit 0\n')
    conf=root/"wireguard.conf"; conf.write_text(WGCONF.replace("198.51.100.20:432","[2001:db8::20]:432")); conf.chmod(0o600)
    staged=root/"dataplane-start"; staged.write_text(START.read_text().replace('WGCONF="/var/run/hideme/wireguard.conf"',f'RUNDIR="{root}"\nWGCONF="$RUNDIR/wireguard.conf"')); staged.chmod(0o755)
    env=os.environ.copy(); env.update(PATH=f"{bindir}:/usr/bin:/bin",TEST_LOG=str(log))
    result=subprocess.run([str(staged)],env=env,text=True,capture_output=True)
    assert result.returncode!=0 and "ipv6_wireguard_endpoint_not_supported" in result.stderr
    assert not log.exists() or not log.read_text().strip()
print("IPv6 endpoint fail-closed preflight: PASS")
 "$3" ;; show) echo "0x484e" ;; *) exit 2 ;; esac
''')
    executable(bindir/"nft",r'''#!/bin/sh
echo "nft $*" >>"$TEST_LOG"
case "$1" in list) [ ! -f "$TEST_STATE/nft" ] ;; -f) cat >>"$TEST_LOG"; touch "$TEST_STATE/nft" ;; delete) rm -f "$TEST_STATE/nft" ;; *) exit 2 ;; esac
''')
    rundir=root/"run/hideme"; rundir.mkdir(parents=True)
    conf=rundir/"wireguard.conf"; conf.write_text(WGCONF); conf.chmod(0o600)
    staged=root/"dataplane-start"; staged.write_text(START.read_text().replace('WGCONF="/var/run/hideme/wireguard.conf"',f'WGCONF="{conf}"')); staged.chmod(0o755)
    staged_stop=root/"dataplane-stop"; staged_stop.write_text(STOP.read_text().replace('RUNDIR="/var/run/hideme"',f'RUNDIR="{rundir}"')); staged_stop.chmod(0o755)
    result=subprocess.run([str(staged)],env=env,text=True,capture_output=True)
    assert result.returncode==0,(result.stdout,result.stderr)
    assert "ipv4_dataplane=installed" in result.stdout and "ipv6_dataplane=blocked" in result.stdout
    lines=log.read_text().splitlines()
    nft_i=next(i for i,x in enumerate(lines) if x=="nft -f -")
    unreachable_i=next(i for i,x in enumerate(lines) if "route add unreachable default" in x)
    iface_i=next(i for i,x in enumerate(lines) if x=="ip link add dev hideme0 type wireguard")
    wg_i=next(i for i,x in enumerate(lines) if x.startswith("wg setconf hideme0"))
    tunnel_i=next(i for i,x in enumerate(lines) if "route add default dev hideme0" in x)
    assert nft_i<unreachable_i<iface_i<wg_i<tunnel_i
    assert any('meta mark 0x484d oifname != "hideme0" counter reject' in x for x in lines)
    assert any("FwMark=0x484e" in x for x in lines)
    pidfile=rundir/"socks.pid"; pidfile.write_text(str(os.getpid()))
    blocked=subprocess.run([str(staged_stop)],env=env,text=True,capture_output=True)
    assert blocked.returncode!=0 and "stop_socks_before_dataplane" in blocked.stderr
    pidfile.unlink()
    stopped=subprocess.run([str(staged_stop)],env=env,text=True,capture_output=True)
    assert stopped.returncode==0,(stopped.stdout,stopped.stderr)
    lines=log.read_text().splitlines()
    assert max(i for i,x in enumerate(lines) if x=="ip link delete dev hideme0") < max(i for i,x in enumerate(lines) if x=="nft delete table inet hideme")
    print("mocked dataplane activation/teardown ordering: PASS")
    print("Kernel WireGuard, nftables runtime, routing, and WAN leak tests remain outstanding.")
with tempfile.TemporaryDirectory(prefix="hideme-dp-v6-") as td:
    root=Path(td); bindir=root/"bin"; bindir.mkdir()
    executable(bindir/"id","#!/bin/sh\necho 0\n")
    log=root/"commands.log"
    for name in ("ip","wg","nft"): executable(bindir/name,'#!/bin/sh\necho called >>"$TEST_LOG"\nexit 0\n')
    conf=root/"wireguard.conf"; conf.write_text(WGCONF.replace("198.51.100.20:432","[2001:db8::20]:432")); conf.chmod(0o600)
    staged=root/"dataplane-start"; staged.write_text(START.read_text().replace('WGCONF="/var/run/hideme/wireguard.conf"',f'WGCONF="{conf}"')); staged.chmod(0o755)
    env=os.environ.copy(); env.update(PATH=f"{bindir}:/usr/bin:/bin",TEST_LOG=str(log))
    result=subprocess.run([str(staged)],env=env,text=True,capture_output=True)
    assert result.returncode!=0 and "ipv6_wireguard_endpoint_not_supported" in result.stderr
    assert not log.exists() or not log.read_text().strip()
print("IPv6 endpoint fail-closed preflight: PASS")
