/*
 * hide.me marked DNS resolver.
 * Sends a DNS A query directly to a numeric resolver over a socket carrying
 * SO_MARK=0xff. No libc resolver, dnsmasq, proxy environment, or global
 * resolver configuration is involved. Any error is fail-closed.
 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#ifndef SO_MARK
#define SO_MARK 36
#endif
#define CONTROL_MARK 0x000000ffU
#define DNS_PORT 53
#define DNS_PACKET 1500

static int encode_name(const char *name, unsigned char *out, size_t cap, size_t *used)
{
    const char *p = name;
    size_t n = 0;
    if (!name || !*name || strlen(name) > 253) return -1;
    while (*p) {
        const char *dot = strchr(p, '.');
        size_t len = dot ? (size_t)(dot - p) : strlen(p);
        if (!len || len > 63 || n + len + 1 >= cap) return -1;
        if (p[0] == '-' || p[len - 1] == '-') return -1;
        for (size_t i = 0; i < len; i++) {
            unsigned char c = (unsigned char)p[i];
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                  (c >= '0' && c <= '9') || c == '-')) return -1;
        }
        out[n++] = (unsigned char)len;
        memcpy(out + n, p, len);
        n += len;
        if (!dot) break;
        p = dot + 1;
        if (!*p) return -1;
    }
    if (n + 1 > cap) return -1;
    out[n++] = 0;
    *used = n;
    return 0;
}

static int skip_name(const unsigned char *p, const unsigned char *end, size_t *used)
{
    size_t n = 0;
    while (p + n < end) {
        unsigned char c = p[n];
        if ((c & 0xc0) == 0xc0) {
            if (p + n + 1 >= end) return -1;
            n += 2;
            *used = n;
            return 0;
        }
        if (c & 0xc0) return -1;
        n++;
        if (c == 0) {
            *used = n;
            return 0;
        }
        if (p + n + c > end) return -1;
        n += c;
    }
    return -1;
}

int main(int argc, char **argv)
{
    unsigned char query[DNS_PACKET], reply[DNS_PACKET], qname[256];
    struct sockaddr_in resolver, peer;
    socklen_t peer_len = sizeof(peer);
    struct timeval timeout = { .tv_sec = 3, .tv_usec = 0 };
    uint32_t mark = CONTROL_MARK;
    size_t qlen = 0, off, name_len;
    int fd, rc = 1;
    ssize_t received;
    unsigned short id;
    if (argc != 3) {
        fprintf(stderr, "usage: hideme-dns-resolve <hostname> <resolver-ipv4>\n");
        return 2;
    }
    if (encode_name(argv[1], qname, sizeof(qname), &name_len) < 0) {
        fprintf(stderr, "invalid hostname\n");
        return 2;
    }
    memset(&resolver, 0, sizeof(resolver));
    resolver.sin_family = AF_INET;
    resolver.sin_port = htons(DNS_PORT);
    if (inet_pton(AF_INET, argv[2], &resolver.sin_addr) != 1) {
        fprintf(stderr, "resolver must be a numeric IPv4 address\n");
        return 2;
    }

    memset(query, 0, sizeof(query));
    id = (unsigned short)((unsigned long)time(NULL) ^ (unsigned long)getpid() ^ (unsigned long)getuid());
    query[0] = (unsigned char)(id >> 8);
    query[1] = (unsigned char)id;
    query[2] = 0x01; query[5] = 0x01; /* recursion desired, QDCOUNT=1 */
    qlen = 12;
    memcpy(query + qlen, qname, name_len); qlen += name_len;
    query[qlen++] = 0; query[qlen++] = 1; /* QTYPE A */
    query[qlen++] = 0; query[qlen++] = 1; /* QCLASS IN */

    fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0) { perror("socket"); return 1; }
    if (setsockopt(fd, SOL_SOCKET, SO_MARK, &mark, sizeof(mark)) < 0) {
        perror("SO_MARK"); close(fd); return 1;
    }
    if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) < 0) {
        perror("SO_RCVTIMEO"); close(fd); return 1;
    }
    if (sendto(fd, query, qlen, 0, (struct sockaddr *)&resolver, sizeof(resolver)) < 0) {
        perror("DNS send"); close(fd); return 1;
    }
    received = recvfrom(fd, reply, sizeof(reply), 0, (struct sockaddr *)&peer, &peer_len);
    close(fd);
    if (received < 12) { fprintf(stderr, "DNS response missing or truncated\n"); return 1; }
    if (peer.sin_family != AF_INET || peer.sin_port != resolver.sin_port ||
        peer.sin_addr.s_addr != resolver.sin_addr.s_addr) {
        fprintf(stderr, "DNS response source mismatch\n"); return 1;
    }
    if (reply[0] != query[0] || reply[1] != query[1] || !(reply[2] & 0x80) ||
        (reply[2] & 0x02) || (reply[3] & 0x0f) != 0) {
        fprintf(stderr, "DNS response invalid, truncated, or error status\n"); return 1;
    }
    if (reply[7] == 0 && reply[6] == 0) {
        fprintf(stderr, "DNS response contains no answers\n"); return 1;
    }
    off = 12;
    if (skip_name(reply + off, reply + received, &name_len) < 0) return 1;
    off += name_len + 4;
    if (off > (size_t)received) return 1;
    unsigned int answers = ((unsigned int)reply[6] << 8) | reply[7];
    for (unsigned int i = 0; i < answers; i++) {
        unsigned short type, klass, rdlen;
        char address[INET_ADDRSTRLEN];
        if (skip_name(reply + off, reply + received, &name_len) < 0) goto done;
        off += name_len;
        if (off + 10 > (size_t)received) goto done;
        type = (unsigned short)((reply[off] << 8) | reply[off + 1]);
        klass = (unsigned short)((reply[off + 2] << 8) | reply[off + 3]);
        rdlen = (unsigned short)((reply[off + 8] << 8) | reply[off + 9]);
        off += 10;
        if (off + rdlen > (size_t)received) goto done;
        if (type == 1 && klass == 1 && rdlen == 4 &&
            inet_ntop(AF_INET, reply + off, address, sizeof(address))) {
            puts(address);
            rc = 0;
        }
        off += rdlen;
    }
done:
    if (rc) fprintf(stderr, "DNS response has no usable IPv4 address\n");
    return rc;
}
