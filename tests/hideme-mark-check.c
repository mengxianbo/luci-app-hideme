/*
 * Disposable local verification for the hide.me SO_MARK interposer.
 * No network connection is made.
 */
#include <stdint.h>
#include <stdlib.h>
#include <errno.h>
#include <stdio.h>
#include <sys/socket.h>
#include <unistd.h>

#ifndef SO_MARK
#define SO_MARK 36
#endif

static int check_family(int family, uint32_t expected)
{
    int fd = socket(family, SOCK_STREAM, 0);
    uint32_t mark = 0;
    socklen_t len = sizeof(mark);

    if (fd < 0) {
        perror("socket (SO_MARK interposer may have failed closed)");
        return 1;
    }
    if (getsockopt(fd, SOL_SOCKET, SO_MARK, &mark, &len) < 0) {
        perror("getsockopt(SO_MARK)");
        close(fd);
        return 1;
    }
    close(fd);

    if (mark != expected) {
        fprintf(stderr, "family %d: expected mark 0x%08x, got 0x%08x\n",
                family, expected, mark);
        return 1;
    }
    printf("family %d: SO_MARK=0x%08x PASS\n", family, mark);
    return 0;
}

int main(void)
{
    int failed = 0;
    const char *value = getenv("HIDEME_EXPECT_MARK");
    char *end = NULL;
    unsigned long parsed = 0x000000ffU;
    if (value && *value) {
        if (value[0] == '-') return 2;
        errno = 0;
        parsed = strtoul(value, &end, 0);
        if (errno || end == value || !end || *end ||
            parsed == 0 || parsed > UINT32_MAX) return 2;
    }
    failed |= check_family(AF_INET, (uint32_t)parsed);
    failed |= check_family(AF_INET6, (uint32_t)parsed);
    return failed;
}
