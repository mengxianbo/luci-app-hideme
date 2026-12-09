#!/usr/bin/env python3
"""Exercise the real curl binary through LD_PRELOAD and observe nft packet marks."""
import json
import os
import socketserver
import subprocess
import threading
import uuid
from http.server import BaseHTTPRequestHandler

MARK_LIB = "/tmp/libhideme-mark.so"
CURL = "/usr/bin/curl"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")
    def log_message(self, *_args):
        pass

def run(args, **kwargs):
    return subprocess.run(args, check=True, text=True, capture_output=True, **kwargs)

def counter_packets(table):
    data = json.loads(run(["nft", "-j", "list", "chain", "inet", table, "output"]).stdout)
    def walk(value):
        if isinstance(value, dict):
            counter = value.get("counter")
            if isinstance(counter, dict) and "packets" in counter:
                yield int(counter["packets"])
            for child in value.values():
                yield from walk(child)
        elif isinstance(value, list):
            for child in value:
                yield from walk(child)
    return sum(walk(data))

def main():
    if os.geteuid() != 0:
        raise SystemExit("must run as root")
    if not os.path.isfile(MARK_LIB) or not os.path.isfile(CURL):
        raise SystemExit("mark library or curl binary missing")
    table = "hmci_" + uuid.uuid4().hex[:10]
    server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        run(["nft", "add", "table", "inet", table])
        run(["nft", "add", "chain", "inet", table, "output",
             "{ type filter hook output priority mangle ; policy accept ; }"])
        run(["nft", "add", "rule", "inet", table, "output",
             "meta", "mark", "0x000000ff", "counter"])
        env = os.environ.copy()
        for key in ("http_proxy", "https_proxy", "all_proxy",
                    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
            env.pop(key, None)
        env["LD_PRELOAD"] = MARK_LIB
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        response = run([CURL, "--silent", "--show-error", "--noproxy", "*",
                        "--connect-timeout", "3", url], env=env)
        if response.stdout != "ok":
            raise SystemExit("curl local probe returned unexpected body")
        packets = counter_packets(table)
        if packets < 1:
            raise SystemExit("curl network socket did not produce nft packets with SO_MARK=0xff")
        print("real curl SO_MARK runtime integration: PASS (nft packets=%d)" % packets)
    finally:
        server.shutdown()
        server.server_close()
        subprocess.run(["nft", "delete", "table", "inet", table],
                       check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    main()
