#!/usr/bin/env python3
"""Prove the marked DNS helper sends its real UDP query with SO_MARK=0xff."""
import os, socket, struct, subprocess, threading, uuid

BIN = os.environ.get("HIDEME_DNS_RESOLVER", "/tmp/hideme-dns-resolve")

class DNS(socketserver if False else object):
    pass

def main():
    if os.geteuid() != 0:
        raise SystemExit("must run as root")
    table = "hmdns_" + uuid.uuid4().hex[:10]
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 53))
    server.settimeout(5)
    seen = []
    def serve():
        try:
            data, peer = server.recvfrom(2048)
            seen.append(data)
            # Copy the query and append one compressed A answer.
            qd_end = 12
            while data[qd_end] != 0:
                qd_end += 1 + data[qd_end]
            qd_end += 5
            answer = (data[:2] + b"\x81\x80" + data[4:6] +
                      b"\x00\x01\x00\x00\x00\x00" + data[12:qd_end] +
                      b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04\xc0\x00\x02\x09")
            server.sendto(answer, peer)
        except socket.timeout:
            pass
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        subprocess.run(["nft", "add", "table", "inet", table], check=True)
        subprocess.run(["nft", "add", "chain", "inet", table, "output",
                        "{ type filter hook output priority mangle ; policy accept ; }"], check=True)
        subprocess.run(["nft", "add", "rule", "inet", table, "output",
                        "ip", "daddr", "127.0.0.1", "udp", "dport", "53",
                        "meta", "mark", "0xff", "counter"], check=True)
        subprocess.run([BIN, "hideme-ci.invalid", "127.0.0.1"], check=True,
                       text=True, capture_output=True)
        thread.join(timeout=1)
        if not seen:
            raise SystemExit("DNS test server did not receive a query")
        rules = subprocess.run(["nft", "-j", "list", "chain", "inet", table, "output"],
                               check=True, text=True, capture_output=True)
        import json
        obj = json.loads(rules.stdout)
        def counters(v):
            if isinstance(v, dict):
                c = v.get("counter")
                if isinstance(c, dict) and "packets" in c:
                    yield int(c["packets"])
                for x in v.values(): yield from counters(x)
            elif isinstance(v, list):
                for x in v: yield from counters(x)
        count = sum(counters(obj))
        if count < 1:
            raise SystemExit("DNS query did not carry SO_MARK=0xff")
        print("marked DNS socket + nftables counter: PASS")
    finally:
        server.close()
        subprocess.run(["nft", "delete", "table", "inet", table], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    main()
