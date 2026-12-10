#!/usr/bin/env python3
"""Static contract for the provider SO_MARK interposer."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = (root / "native/hideme-mark-preload.c").read_text()
check = (root / "tests/hideme-mark-check.c").read_text()

for token in (
    "int socket(int domain, int type, int protocol)",
    "SYS_socket",
    "AF_INET || domain == AF_INET6",
    "SYS_setsockopt",
    "SOL_SOCKET, SO_MARK",
    "HIDEME_CONTROL_MARK 0x000000ffU",
    "SYS_close",
    "errno = saved_errno",
):
    assert token in src, f"missing fail-closed mark behavior: {token}"

for token in ("getsockopt(fd, SOL_SOCKET, SO_MARK", "0x000000ffU",
              "AF_INET", "AF_INET6", "HIDEME_EXPECT_MARK",
              "expected mark 0x%08x", "parsed == 0", "value[0] == '-'"):
    assert token in check, f"missing local mark readback: {token}"

for forbidden in ("connect(", "execve(", "system(", "fork("):
    assert forbidden not in check, f"checker must not perform network/process action: {forbidden}"

print("provider SO_MARK interposer static contract: PASS")
print("Runtime mark readback, capability and PassWall counter checks remain required.")
