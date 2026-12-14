#!/usr/bin/env python3
"""Transparent logging proxy for the OpenAI API (used for the SPELL re-run of timed-out tasks).

Why: Spell v0.1.0 only reports token usage when it finishes; if the harness kills it at the 3600 s cap, usage is
lost (recorded as 0). This proxy sits between the Spell process (inside the task container) and api.openai.com
and appends one JSON line per API call (usage, status, latency) to a host file with fsync, so the log survives
killing any process. It forwards requests and responses unchanged. It never logs headers, request bodies or keys.

usage: usage_proxy.py --port 8801:logs/usage_a.jsonl --port 8802:logs/usage_b.jsonl [--cap-usd 12] [--bind 0.0.0.0]
Per-call cost = gpt-5.4 list price (input 2.50, cached 0.25, output 15.00 per 1M; long-context tier above 272k input
tokens = 2x input, 1.5x output), same table as upstream usage_accounting.
Spend cap: when the sum over all ports exceeds --cap-usd, further calls get HTTP 503 and <cap-file> is created.
"""
import argparse, http.client, json, os, ssl, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PRICE = {"input": 2.50, "cached": 0.25, "output": 15.00}
LC_THRESHOLD = 272_000
LOCK = threading.Lock()
TOTAL = {"usd": 0.0}
ARGS = None

def call_cost(inp, cached, out):
    lc = inp > LC_THRESHOLD
    im, om = (2.0, 1.5) if lc else (1.0, 1.0)
    uncached = max(0, inp - cached)
    return (uncached * PRICE["input"] * im + cached * PRICE["cached"] * im + out * PRICE["output"] * om) / 1e6

def extract_usage(body: bytes, ctype: str):
    try:
        text = body.decode("utf-8", errors="replace")
        if "event-stream" in (ctype or ""):
            last = None
            for line in text.splitlines():
                if line.startswith("data:") and "response.completed" in line:
                    last = json.loads(line[5:].strip())
            obj = (last or {}).get("response") or {}
        else:
            obj = json.loads(text)
        return obj.get("usage"), obj.get("id"), obj.get("model"), obj.get("status")
    except Exception:
        return None, None, None, None

def make_handler(logpath):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a):
            pass
        def _do(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else b""
            if TOTAL["usd"] > ARGS.cap_usd:
                msg = json.dumps({"error": {"message": "spend cap reached (proxy)", "type": "proxy_cap"}}).encode()
                open(ARGS.cap_file, "w").write("cap hit %.2f\n" % TOTAL["usd"])
                self.send_response(503); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(msg))); self.end_headers(); self.wfile.write(msg)
                return
            hdrs = {k: v for k, v in self.headers.items()
                    if k.lower() not in ("host", "content-length", "connection", "accept-encoding", "transfer-encoding")}
            hdrs["Accept-Encoding"] = "identity"
            t0 = time.time()
            status, rbody, rh = 599, b"", {}
            try:
                c = http.client.HTTPSConnection("api.openai.com", timeout=1500, context=ssl.create_default_context())
                c.request(self.command, self.path, body=body or None, headers=hdrs)
                r = c.getresponse()
                rbody = r.read(); status = r.status; rh = {k.lower(): v for k, v in r.getheaders()}
                c.close()
            except Exception as e:
                rbody = json.dumps({"error": {"message": "proxy upstream error: %s" % type(e).__name__}}).encode()
                rh = {"content-type": "application/json"}
            lat = time.time() - t0
            usage, rid, model, st = extract_usage(rbody, rh.get("content-type", ""))
            rec = {"ts": time.strftime("%FT%T%z"), "path": self.path, "status": status, "latency_s": round(lat, 2),
                   "resp_id": rid, "model": model, "resp_status": st,
                   "x_request_id": rh.get("x-request-id")}
            if isinstance(usage, dict):
                inp = int(usage.get("input_tokens") or 0)
                cached = int((usage.get("input_tokens_details") or {}).get("cached_tokens") or 0)
                out = int(usage.get("output_tokens") or 0)
                reas = int((usage.get("output_tokens_details") or {}).get("reasoning_tokens") or 0)
                cost = call_cost(inp, cached, out)
                rec.update(input_tokens=inp, cached_input_tokens=cached, output_tokens=out, reasoning_tokens=reas,
                           total_tokens=inp + out, cost_usd=round(cost, 6))
                with LOCK:
                    TOTAL["usd"] += cost
            with LOCK:
                with open(logpath, "a") as f:
                    f.write(json.dumps(rec) + "\n"); f.flush(); os.fsync(f.fileno())
            self.send_response(status)
            for k in ("content-type", "x-request-id", "openai-processing-ms"):
                if k in rh:
                    self.send_header(k, rh[k])
            self.send_header("Content-Length", str(len(rbody))); self.end_headers(); self.wfile.write(rbody)
        do_POST = do_GET = _do
    return H

def main():
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", action="append", required=True, help="PORT:LOGFILE")
    ap.add_argument("--cap-usd", type=float, default=12.0)
    ap.add_argument("--cap-file", default="logs/PROXY_CAP_HIT")
    ap.add_argument("--bind", default="0.0.0.0")
    ARGS = ap.parse_args()
    servers = []
    for spec in ARGS.port:
        port, logpath = spec.split(":", 1)
        os.makedirs(os.path.dirname(logpath) or ".", exist_ok=True)
        s = ThreadingHTTPServer((ARGS.bind, int(port)), make_handler(logpath))
        s.daemon_threads = True
        threading.Thread(target=s.serve_forever, daemon=True).start()
        servers.append(s)
        print("listening", ARGS.bind, port, "->", logpath, flush=True)
    while True:
        time.sleep(30)
        print(time.strftime("%T"), "total usd %.4f" % TOTAL["usd"], flush=True)

if __name__ == "__main__":
    main()
