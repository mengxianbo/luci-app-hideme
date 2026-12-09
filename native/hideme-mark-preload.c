/*
 * hide.me provider-process socket mark interposer.
 *
 * Scope this with LD_PRELOAD on the provider transport process only.
 * Every AF_INET/AF_INET6 socket created through libc socket() is marked
 * with the complete 32-bit PassWall exemption mark before it is returned.
 * Failure is fail-closed: the descriptor is closed and socket() fails.
 *
 * This does not mark sockets created by raw syscalls or other processes.
 * Runtime verification and target-libc compatibility are mandatory.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <unistd.h>

#ifndef SO_MARK
#define SO_MARK 36
#endif

#define HIDEME_CONTROL_MARK 0x000000ffU

static int configured_mark(uint32_t *mark)
{
    const char *value = getenv("HIDEME_SOCKET_MARK");
    char *end = NULL;
    unsigned long parsed;
    if (!value || !*value) { *mark = HIDEME_CONTROL_MARK; return 0; }
    if (value[0] == '-') return -1;
    errno = 0;
    parsed = strtoul(value, &end, 0);
    if (errno || !end || *end || parsed > UINT32_MAX || parsed == 0) return -1;
    *mark = (uint32_t)parsed;
    return 0;
}

int socket(int domain, int type, int protocol)
{
    long fd;
    uint32_t mark;
    if (configured_mark(&mark) < 0) { errno = EINVAL; return -1; }
    fd = syscall(SYS_socket, domain, type, protocol);

    if (fd < 0)
        return (int)fd;

    if (domain == AF_INET || domain == AF_INET6) {
        if (syscall(SYS_setsockopt, (int)fd, SOL_SOCKET, SO_MARK,
                    &mark, sizeof(mark)) < 0) {
            int saved_errno = errno;
            syscall(SYS_close, (int)fd);
            errno = saved_errno;
            return -1;
        }
    }

    return (int)fd;
}
