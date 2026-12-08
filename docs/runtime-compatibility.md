# Runtime compatibility: physical, QEMU/KVM, and PVE LXC

The LuCI application is architecture-independent. It does not bundle a kernel-specific `.ko` file. The package declares `wireguard-tools` as an installation dependency, so the `wg` userspace utility is installed with the plugin. The runtime preparation helper verifies it and can repair a missing installation from configured OpenWrt feeds. Kernel support is prepared separately according to the detected execution environment.

## Supported execution models

| Environment | Kernel provider | Preparation behavior |
| --- | --- | --- |
| Physical OpenWrt | The running local OpenWrt kernel | Read the installed `kernel` package version, require the candidate `kmod-wireguard` metadata to declare the exact same kernel dependency, then let opkg enforce dependencies again during installation |
| QEMU/KVM | The VM's own guest OpenWrt kernel | Same exact ABI check against the guest's installed kernel package; never borrow a module from the hypervisor |
| PVE LXC | The PVE host kernel shared with the container | Never install or load a kernel module inside the container; install only `wireguard-tools`, then test whether the host kernel and container capabilities permit interface creation |

## Automatic preparation

`/usr/libexec/hideme/platform-check` detects LXC, QEMU/KVM, or physical/unknown execution. It requires and invokes `wireguard-prepare` (it never silently skips this step), then independently checks for the `wg` command and performs a real temporary WireGuard interface create/delete test.

For physical and QEMU/KVM environments:

1. If a WireGuard interface can already be created, retain the working kernel support and install only missing userspace tools.
2. Otherwise, read the installed OpenWrt `kernel` package version.
3. Refresh the configured package indexes and inspect the `kmod-wireguard` candidate's explicit `Depends: kernel (= ...)` metadata.
4. Require an exact string match with the installed kernel package version. Missing metadata or any mismatch is a hard failure.
5. Parse the candidate package's explicit `Depends: kernel (= ...)` field and require an exact string match with the installed kernel package ABI. The candidate ABI and installed ABI are returned to LuCI for display.
6. Install `kmod-wireguard` and `wireguard-tools` through opkg without force flags. The package manager performs its own dependency validation.
7. Load the module when `modprobe` is available and repeat the real interface create/delete probe.

For PVE LXC, `uname -r` is the shared host kernel release. The helper never requests `kmod-wireguard`, never invokes `modprobe`, and never attempts to install a guest kernel module. It installs only `wireguard-tools`, displays the host kernel release, and performs the same real interface create/delete test. That test proves the host kernel's WireGuard implementation is available to the container and that its network namespace has the required capabilities. Installing a host module from inside an LXC container is deliberately not attempted.

## Fail-closed guarantees

- No bundled module tied to one device, kernel version, or ABI.
- No ABI inference from `uname -r` alone.
- No `--force-depends`, `--force-overwrite`, manual module insertion, or fallback to a different kernel package.
- If the candidate's kernel dependency cannot be read or does not exactly match, installation stops and LuCI reports the installed and candidate ABI values.
- If the `wg` utility is missing or the real interface create/delete probe fails, service startup stops.
- No SOCKS5 listener or VPN dataplane may be activated unless the complete routing and kill-switch checks also pass.
- A missing host module or insufficient container capabilities in LXC is a hard failure.
- The helper does not change default routes, DNS, DHCP, PassWall, or OpenRung.

## Implementation boundary

This layer prepares and verifies WireGuard prerequisites. It does not by itself certify the VPN dataplane, policy routing, kill switch, or SOCKS5 service. Those components must pass their own checks before activation; the current init service remains fail-closed until the complete activation contract is implemented and tested.
