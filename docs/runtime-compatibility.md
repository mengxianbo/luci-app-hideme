# Runtime compatibility: physical, QEMU/KVM, and PVE LXC

The LuCI application package is architecture-independent and must not hard-depend on a kernel module. Kernel modules are tied to the exact OpenWrt kernel build/ABI, not merely to the Linux version string. Therefore the application IPK does not install or force-install `kmod-wireguard`.

## Supported execution models

| Environment | WireGuard kernel provider | Required runtime conditions |
| --- | --- | --- |
| Physical OpenWrt x86_64 | The physical machine's running OpenWrt kernel | Matching `kmod-wireguard` is built/installed for this exact firmware kernel; `wg` userspace tool exists; interface creation succeeds |
| PVE QEMU/KVM VM | The VM's own guest OpenWrt kernel | Matching guest-kernel `kmod-wireguard`; `wg` exists; guest can create a WireGuard interface |
| PVE LXC | The PVE host kernel, shared with the container | Host has WireGuard support loaded/available; container has the required network-admin capability in its network namespace; `wg` userspace tool exists in the container; interface creation succeeds |

## Package dependency policy

The LuCI application package depends only on architecture-independent application/runtime libraries. It intentionally does not declare `kmod-wireguard` or `wireguard-tools` as hard dependencies:

- A QEMU/KVM or physical machine must obtain its kernel module from the exact firmware build's package feed/image. Never install a module from a different kernel ABI.
- An LXC container must not install a guest-style `kmod-wireguard`. The host provides the kernel implementation. The container still needs the `wg` userspace utility; its package must be installable without pulling a container kernel module. This repository must provide/test that LXC-safe userspace package before claiming end-to-end LXC support.
- Removing a package dependency is not proof of runtime support. The service must refuse activation unless both `wg` and a real WireGuard interface-create/delete probe succeed.

## Runtime capability probe

`/usr/libexec/hideme/platform-check` reports the detected execution model, kernel version, presence of `wg`, and whether the current namespace can create a WireGuard interface. The probe creates a uniquely named temporary interface and immediately deletes it. It does not change routes, firewall, DNS, DHCP, PassWall, or OpenRung.

The probe is capability-based: if LXC detection is ambiguous, successful interface creation is still the decisive test. It does not attempt to load a kernel module inside an LXC container.

## Fail-closed requirements

- No `--force-depends`, `--force-overwrite`, or ABI bypass for kernel modules.
- Never download a random `kmod-wireguard` based only on `uname -r`; the kernel package ABI/hash must match exactly.
- Do not open the SOCKS5 listener unless the WireGuard kernel capability, userspace tools, policy-routing rules, kill switch, and tunnel health have all been validated.
- On LXC, a missing host module or missing container network capability is a hard error. Do not silently fall back to ordinary WAN.
- The fixed SOCKS5 endpoint remains `127.0.0.1:44026`; the main default route and global DNS/DHCP remain untouched.

## Current implementation boundary

This compatibility layer removes the kernel-specific dependencies from the LuCI control-plane IPK and adds a runtime capability probe. It does **not** yet provide the LXC-safe `wg` package or complete provider/dataplane/SOCKS activation. Until those units and end-to-end leak tests are implemented, the init service remains deliberately fail-closed and this build must not be described as a working VPN client.
