#!/usr/bin/env python3
"""
Interactive cache simulator UI.   Run:  python ui_server.py
Opens http://localhost:8000 in your browser. Uses only the Python standard
library and the same Cache class from cache_sim.py (no extra packages).
"""
import json
import os
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import ui_workloads
from cache_sim import Cache

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_ADDRESSES = 5000
MAX_BLOCKS = 4096      # keeps the page (and server memory) responsive
MAX_BODY = 40 * 1024 * 1024


def parse_addresses(text, plain_base):
    """Accepts: 0x1A, 26, 'R 0x1A', 'W 0x1A' separated by spaces/commas/newlines."""
    out = []
    for line in text.replace(",", " ").splitlines():
        toks = line.split()
        op = "R"
        for tok in toks:
            if tok.upper() in ("R", "W"):
                op = tok.upper()
                continue
            try:
                if tok.lower().startswith("0x"):
                    v = int(tok, 16)
                elif plain_base == "hex":
                    v = int(tok, 16)
                else:
                    v = int(tok, 10)
            except ValueError:
                raise ValueError(f"'{tok}' is not a valid address "
                                 f"(use 0x1A hex or plain {plain_base} numbers)")
            if v < 0:
                raise ValueError("addresses cannot be negative")
            out.append((op, v))
            op = "R"
    if not out:
        raise ValueError("please enter at least one address")
    if len(out) > MAX_ADDRESSES:
        raise ValueError(f"too many addresses (max {MAX_ADDRESSES} in the UI; "
                         "use cache_sim.py for big traces)")
    return out


def simulate(payload):
    capacity = int(payload.get("capacity", 64))
    block = int(payload.get("block", 16))
    assoc = int(payload.get("assoc", 1))
    policy = str(payload.get("policy", "LRU")).upper()
    ops = parse_addresses(payload.get("addresses", ""), payload.get("base", "decimal"))

    if block > 0 and capacity // block > MAX_BLOCKS:
        raise ValueError(f"the UI shows at most {MAX_BLOCKS} blocks; "
                         "use cache_sim.py for bigger caches")
    c = Cache(capacity, block, assoc, policy, seed=42)   # raises ValueError if invalid
    top = max(a for _, a in ops)
    if top >= 1 << 64:
        raise ValueError("addresses must be below 2^64")
    addr_bits = 16 if top < (1 << 16) else 32 if top < (1 << 32) else 64
    addr_bits = max(addr_bits, c.offset_bits + c.index_bits + 1)
    tag_len = addr_bits - c.index_bits - c.offset_bits
    H = lambda v: "0x%X" % v        # all numbers sent as text: no float rounding in the browser

    seen, steps = set(), []
    for n, (op, a) in enumerate(ops, 1):
        block_no = a >> c.offset_bits
        idx = block_no & c.index_mask
        tag = block_no >> c.index_bits
        before = list(c.sets[idx])
        hit = c.access(a)
        after = list(c.sets[idx])
        evicted = [t for t in before if t not in after]
        cold = block_no not in seen
        seen.add(block_no)
        full = format(a, "0%db" % addr_bits)
        steps.append(dict(n=n, op=op, address=H(a), block=str(block_no), index=idx, tag=H(tag),
                          hit=hit, evicted=H(evicted[0]) if evicted else None,
                          reason=None if hit else ("cold" if cold else "conflict/capacity"),
                          set_after=[H(t) for t in after],
                          bits=dict(tag=full[:tag_len], index=full[tag_len:tag_len + c.index_bits],
                                    offset=full[tag_len + c.index_bits:])))
    return dict(
        config=dict(capacity=c.capacity, block=c.block_size, assoc=c.assoc,
                    num_sets=c.num_sets, policy=c.policy, offset_bits=c.offset_bits,
                    index_bits=c.index_bits, addr_bits=addr_bits),
        steps=steps, final=c.stats())


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        page = {"/": "index.html", "/index.html": "index.html", "/business": "index.html",
                "/workloads": "workloads.html"}.get(url.path)
        if page:
            with open(os.path.join(HERE, "ui", page), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif url.path == "/theme.css":
            with open(os.path.join(HERE, "ui", "theme.css"), "rb") as f:
                self._send(200, f.read(), "text/css; charset=utf-8")
        elif url.path == "/api/options":
            self._send(200, json.dumps(ui_workloads.options()))
        elif url.path == "/api/trace.txt":
            self._download(parse_qs(url.query))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def _download(self, query):
        try:
            wl, v, n = (query[k][0] for k in ("workload", "variant", "size"))
            trace = ui_workloads.P.build(wl, v, int(n))[0]
        except (ValueError, KeyError) as e:
            return self._send(400, json.dumps({"error": str(e)}))
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Disposition", f'attachment; filename="{wl}_{v}_{int(n)}.trace"')
        self.end_headers()                      # HTTP/1.0: closing marks the end
        chunk = []
        for line in trace.lines():
            chunk.append(line)
            if len(chunk) == 50000:
                self.wfile.write("".join(chunk).encode())
                chunk = []
        self.wfile.write("".join(chunk).encode())

    def do_POST(self):
        handler = simulate if self.path == "/api/simulate" else ui_workloads.ROUTES.get(self.path)
        if not handler:
            return self._send(404, json.dumps({"error": "not found"}))
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n < 0 or n > MAX_BODY:
                raise ValueError("request too large")
            payload = json.loads(self.rfile.read(n) or b"{}")
            self._send(200, json.dumps(handler(payload)))
        except (ValueError, KeyError, TypeError) as e:
            self._send(400, json.dumps({"error": str(e)}))

    def log_message(self, *a):
        pass


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://localhost:{port}"
    print(f"Cache simulator UI running at {url}   (press Ctrl+C to stop)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
