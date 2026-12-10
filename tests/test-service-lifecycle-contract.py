#!/usr/bin/env python3
"""Lifecycle supervisor ordering and rollback tests; uses mocked helpers only."""
from pathlib import Path
import os, signal, subprocess, tempfile, time

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "root/usr/libexec/hideme/service-run"

def executable(path, body):
    path.write_text(body)
    path.chmod(0o755)

with tempfile.TemporaryDirectory(prefix="hideme-lifecycle-") as td:
    root = Path(td)
    helpers = root / "helpers"
    helpers.mkdir()
    rundir = root / "run"
    log = root / "events"
    env = os.environ.copy()
    env.update(PATH=f"{helpers}:/usr/bin:/bin", HIDEME_LIBEXEC_DIR=str(helpers),
               HIDEME_RUNDIR=str(rundir), TEST_LOG=str(log))
    executable(helpers / "id", "#!/bin/sh\necho 0\n")
    for name, event in (("platform-check", "platform"),
                        ("provider-connect", "connect"),
                        ("dataplane-start", "dataplane-start"),
                        ("dataplane-stop", "dataplane-stop"),
                        ("provider-disconnect", "disconnect")):
        executable(helpers / name, f'#!/bin/sh\necho "{event}" >>"$TEST_LOG"\nexit 0\n')
    executable(helpers / "socks-start", """#!/bin/sh
echo socks-start >>"$TEST_LOG"
trap 'echo socks-term >>"$TEST_LOG"; exit 0' TERM INT HUP
while :; do sleep 1; done
""")
    proc = subprocess.Popen([str(RUN)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.time() + 5
    while time.time() < deadline:
        if log.exists() and "socks-start" in log.read_text():
            break
        if proc.poll() is not None:
            raise AssertionError(proc.communicate())
        time.sleep(0.05)
    assert log.exists() and "socks-start" in log.read_text()
    proc.send_signal(signal.SIGTERM)
    proc.wait(timeout=8)
    events = log.read_text().splitlines()
    assert events[:4] == ["platform", "connect", "dataplane-start", "socks-start"], events
    assert events.index("socks-term") < events.index("dataplane-stop") < events.index("disconnect"), events

with tempfile.TemporaryDirectory(prefix="hideme-rollback-") as td:
    root = Path(td)
    helpers = root / "helpers"
    helpers.mkdir()
    log = root / "events"
    env = os.environ.copy()
    env.update(PATH=f"{helpers}:/usr/bin:/bin", HIDEME_LIBEXEC_DIR=str(helpers),
               HIDEME_RUNDIR=str(root / "run"), TEST_LOG=str(log))
    executable(helpers / "id", "#!/bin/sh\necho 0\n")
    for name in ("platform-check", "provider-connect"):
        executable(helpers / name, f'#!/bin/sh\necho {name} >>"$TEST_LOG"\nexit 0\n')
    executable(helpers / "dataplane-start", '#!/bin/sh\necho dataplane-start >>"$TEST_LOG"\nexit 1\n')
    executable(helpers / "dataplane-stop", '#!/bin/sh\necho dataplane-stop >>"$TEST_LOG"\nexit 0\n')
    executable(helpers / "provider-disconnect", '#!/bin/sh\necho disconnect >>"$TEST_LOG"\nexit 0\n')
    executable(helpers / "socks-start", '#!/bin/sh\necho unexpected-socks >>"$TEST_LOG"\n')
    result = subprocess.run([str(RUN)], env=env, text=True, capture_output=True, timeout=5)
    assert result.returncode != 0
    events = log.read_text().splitlines()
    assert events == ["platform-check", "provider-connect", "dataplane-start", "dataplane-stop", "disconnect"], events

with tempfile.TemporaryDirectory(prefix="hideme-watchdog-") as td:
    root = Path(td)
    helpers = root / "helpers"
    helpers.mkdir()
    log = root / "events"
    env = os.environ.copy()
    env.update(PATH=f"{helpers}:/usr/bin:/bin", HIDEME_LIBEXEC_DIR=str(helpers),
               HIDEME_RUNDIR=str(root / "run"), TEST_LOG=str(log),
               HIDEME_MONITOR_INTERVAL="0")
    executable(helpers / "id", "#!/bin/sh\necho 0\n")
    for name in ("platform-check", "provider-connect", "dataplane-start", "dataplane-stop", "provider-disconnect"):
        event = name
        executable(helpers / name, f'#!/bin/sh\necho "{event}" >>"$TEST_LOG"\nexit 0\n')
    executable(helpers / "wg", "#!/bin/sh\necho peer 1\n")
    executable(helpers / "socks-start", """#!/bin/sh
echo socks-start >>"$TEST_LOG"
trap 'echo socks-term >>"$TEST_LOG"; exit 0' TERM INT HUP
while :; do sleep 1; done
""")
    result = subprocess.run([str(RUN)], env=env, text=True, capture_output=True, timeout=8)
    assert result.returncode != 0, result
    events = log.read_text().splitlines()
    assert "socks-term" in events, events
    assert events.index("socks-term") < events.index("dataplane-stop") < events.index("provider-disconnect"), events

with tempfile.TemporaryDirectory(prefix="hideme-connect-fail-") as td:
    root = Path(td)
    helpers = root / "helpers"
    helpers.mkdir()
    log = root / "events"
    env = os.environ.copy()
    env.update(PATH=f"{helpers}:/usr/bin:/bin", HIDEME_LIBEXEC_DIR=str(helpers),
               HIDEME_RUNDIR=str(root / "run"), TEST_LOG=str(log))
    executable(helpers / "id", "#!/bin/sh\necho 0\n")
    executable(helpers / "platform-check", '#!/bin/sh\necho platform-check >>"$TEST_LOG"\nexit 0\n')
    executable(helpers / "provider-connect", '#!/bin/sh\necho provider-connect >>"$TEST_LOG"\nexit 1\n')
    for name in ("dataplane-start", "dataplane-stop", "provider-disconnect", "socks-start"):
        executable(helpers / name, f'#!/bin/sh\necho {name} >>"$TEST_LOG"\nexit 0\n')
    result = subprocess.run([str(RUN)], env=env, text=True, capture_output=True, timeout=5)
    assert result.returncode != 0
    events = log.read_text().splitlines()
    assert events == ["platform-check", "provider-connect", "provider-disconnect"], events

with tempfile.TemporaryDirectory(prefix="hideme-stale-session-") as td:
    root = Path(td)
    helpers = root / "helpers"
    helpers.mkdir()
    rundir = root / "run"
    rundir.mkdir()
    (rundir / "session.state").write_text("persisted-session\\n")
    log = root / "events"
    env = os.environ.copy()
    env.update(PATH=f"{helpers}:/usr/bin:/bin", HIDEME_LIBEXEC_DIR=str(helpers),
               HIDEME_RUNDIR=str(rundir), TEST_LOG=str(log))
    executable(helpers / "id", "#!/bin/sh\\necho 0\\n")
    executable(helpers / "platform-check", '#!/bin/sh\\necho platform-check >>"$TEST_LOG"\\nexit 0\\n')
    executable(helpers / "provider-disconnect", '#!/bin/sh\\necho disconnect >>"$TEST_LOG"\\nrm -f "$HIDEME_RUNDIR/session.state"\\nexit 0\\n')
    executable(helpers / "provider-connect", '#!/bin/sh\\necho provider-connect >>"$TEST_LOG"\\nexit 0\\n')
    executable(helpers / "dataplane-start", '#!/bin/sh\\necho dataplane-start >>"$TEST_LOG"\\nexit 1\\n')
    executable(helpers / "dataplane-stop", '#!/bin/sh\\necho dataplane-stop >>"$TEST_LOG"\\nexit 0\\n')
    executable(helpers / "socks-start", '#!/bin/sh\\necho unexpected-socks >>"$TEST_LOG"\\n')
    result = subprocess.run([str(RUN)], env=env, text=True, capture_output=True, timeout=5)
    assert result.returncode != 0
    events = log.read_text().splitlines()
    assert events == ["platform-check", "disconnect", "provider-connect",
                      "dataplane-start", "dataplane-stop", "disconnect"], events
    assert not (rundir / "session.state").exists()

print("service supervisor startup, signal teardown, rollback and stale-handshake watchdog: PASS")
print("Live procd, provider API, WireGuard kernel and WAN leak tests remain outstanding.")
