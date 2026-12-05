#!/usr/bin/env python3
"""Tests for Raasta Saathi SIMPLE gateway mode (Simple SMS Gateway app).

Starts app.py in REAL mode with GATEWAY_TYPE=simple against a MOCK
Simple SMS Gateway phone -- a tiny local HTTP server that pretends to
be the free Play Store "Simple SMS Gateway" app on a gateway Android
phone (POST /send-sms, {"phone": "03001234567", "message": "..."},
no auth). No real SMS is sent anywhere in these tests.

Also checks /sms/gateway-incoming accepts generic / SMS Forwarder
style payloads, and that the default sms-gate mode still works.

Run from the sms-system folder:
    python3 -m tests.test_simple_gateway
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(HERE, "app.py")
sys.path.insert(0, HERE)

SIMPLE_PORT = 18761
GATEWAY_PORT = 18762
SMS_GATE_PORT = 18763
MOCK_SIMPLE_PORT = 18764
MOCK_SMSGATE_PORT = 18765

GATEWAY_NUMBER = "03225928278"  # the real gateway SIM used on 2026-12-05
SIMPLE_URL = f"http://127.0.0.1:{MOCK_SIMPLE_PORT}/send-sms"
SMSGATE_URL = f"http://127.0.0.1:{MOCK_SMSGATE_PORT}/message"


# ---------------------------------------------------------------- mock gateway phones
class MockSimpleHandler(BaseHTTPRequestHandler):
    received = []
    fail = False

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            payload = {"_unparsable": raw.decode("utf-8", "replace")}
        MockSimpleHandler.received.append({
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "json": payload,
        })
        if MockSimpleHandler.fail:
            data = json.dumps({"error": "mock gateway down"}).encode()
            self.send_response(500)
        else:
            data = json.dumps({"status": "ok"}).encode()
            self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class MockSmsGateHandler(BaseHTTPRequestHandler):
    received = []

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            payload = {"_unparsable": raw.decode("utf-8", "replace")}
        MockSmsGateHandler.received.append({
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "json": payload,
        })
        data = json.dumps({"id": "mock-1", "status": "queued"}).encode()
        self.send_response(202)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# ---------------------------------------------------------------- helpers
def http_json(method, port, path, payload=None, raw=None, timeout=10):
    url = f"http://127.0.0.1:{port}{path}"
    if raw is not None:
        data = raw.encode() if isinstance(raw, str) else raw
    elif payload is not None:
        data = json.dumps(payload).encode()
    else:
        data = None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode() or "{}"
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"_raw": body}


def start_app(port, db, env_extra):
    env = dict(os.environ)
    env.update(env_extra)
    proc = subprocess.Popen(
        [sys.executable, APP, "--port", str(port), "--db", db],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    for _ in range(50):
        try:
            http_json("GET", port, "/health")
            return proc
        except Exception:
            time.sleep(0.1)
    raise RuntimeError(f"server on port {port} did not start")


def main():
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        print(f"{'PASS' if ok else 'FAIL'}: {name} {detail}")

    # --- unit checks on parse_gateway_webhook (no server needed) ---
    from app import parse_gateway_webhook, parse_gateway_plain_text
    s, b = parse_gateway_webhook({"from": "03001234567", "message": "REG M3"})
    check("parse generic {from, message}", s == "03001234567" and b == "REG M3", f"{s!r} {b!r}")
    s, b = parse_gateway_webhook({"sender": "03001112222", "body": "HELP"})
    check("parse generic {sender, body}", s == "03001112222" and b == "HELP", f"{s!r} {b!r}")
    s, b = parse_gateway_webhook({"phone": "+923007654321", "text": "EMERGENCY"})
    check("parse generic {phone, text}", s == "+923007654321" and b == "EMERGENCY", f"{s!r} {b!r}")
    s, b = parse_gateway_webhook({"message": "From: 03001234567 REG M3"})
    check("parse 'From:' prefix inside message", s == "03001234567" and b == "REG M3", f"{s!r} {b!r}")
    s, b = parse_gateway_plain_text("From: 03001234567\nREG M3")
    check("parse plain-text 'From:' body", s == "03001234567" and b == "REG M3", f"{s!r} {b!r}")
    s, b = parse_gateway_webhook({"event": "sms:received",
                                  "payload": {"sender": "+923001234567", "message": "REG M3"}})
    check("parse sms-gate shape still works", s == "+923001234567" and b == "REG M3", f"{s!r} {b!r}")

    simple_mock = ThreadingHTTPServer(("127.0.0.1", MOCK_SIMPLE_PORT), MockSimpleHandler)
    threading.Thread(target=simple_mock.serve_forever, daemon=True).start()
    smsgate_mock = ThreadingHTTPServer(("127.0.0.1", MOCK_SMSGATE_PORT), MockSmsGateHandler)
    threading.Thread(target=smsgate_mock.serve_forever, daemon=True).start()
    db_simple = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_simple.close()
    db_smsgate = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_smsgate.close()
    proc_simple = proc_smsgate = None
    try:
        proc_simple = start_app(SIMPLE_PORT, db_simple.name, {
            "GATEWAY_MODE": "real",
            "GATEWAY_TYPE": "simple",
            "SMS_SYSTEM_NUMBER": GATEWAY_NUMBER,
            "SMS_GATEWAY_SEND_URL": SIMPLE_URL,
            "SMS_GATEWAY_TIMEOUT": "5",
        })
        proc_smsgate = start_app(SMS_GATE_PORT, db_smsgate.name, {
            "GATEWAY_MODE": "real",
            "SMS_SYSTEM_NUMBER": GATEWAY_NUMBER,
            "SMS_GATEWAY_SEND_URL": SMSGATE_URL,
            "SMS_GATEWAY_USER": "gwuser",
            "SMS_GATEWAY_PASS": "gwpass",
            "SMS_GATEWAY_TIMEOUT": "5",
        })

        def spost(phone, body, path="/sms/incoming"):
            _, d = http_json("POST", SIMPLE_PORT, path,
                             {"from": phone, "to": GATEWAY_NUMBER, "body": body})
            return d

        def sget(path):
            _, d = http_json("GET", SIMPLE_PORT, path)
            return d

        # --- 1. simple-mode send: payload shape, no auth ---
        MockSimpleHandler.received.clear()
        d = spost("03001234567", "REG M3")
        check("simple REG M3 registered", d.get("action") == "registered", d.get("action"))
        posts = MockSimpleHandler.received
        check("simple mock got exactly 1 POST for the REG reply",
              len(posts) == 1, f"got {len(posts)}")
        if posts:
            p = posts[0]
            check("simple POST path is /send-sms", p["path"] == "/send-sms", p["path"])
            check("simple POST body is {phone, message} (no textMessage)",
                  p["json"].get("phone") == "03001234567"
                  and p["json"].get("message") == d["reply"]
                  and "textMessage" not in p["json"]
                  and "phoneNumbers" not in p["json"],
                  str(p["json"])[:140])
            check("simple POST sends NO Authorization header",
                  p["auth"] is None, str(p["auth"]))
        ob = [o for o in sget("/outbox")["outbox"] if o["to_phone"] == "03001234567"]
        check("simple REG reply outbox delivery='sent'",
              ob and ob[0].get("delivery") == "sent", str(ob[:1]))
        st = sget("/gateway-status")
        check("simple /gateway-status gateway_type=simple",
              st.get("gateway_type") == "simple", str(st))

        # --- 2. simple-mode send failure: logged, never claimed sent ---
        MockSimpleHandler.fail = True
        try:
            d = spost("03007778888", "REG M3")
            check("simple gateway-down REG still returns registered reply",
                  d.get("action") == "registered", d.get("action"))
            ob = [o for o in sget("/outbox")["outbox"] if o["to_phone"] == "03007778888"]
            check("simple gateway-down outbox delivery starts with 'failed'",
                  ob and str(ob[0].get("delivery", "")).startswith("failed"),
                  str(ob[:1]))
        finally:
            MockSimpleHandler.fail = False
        d = spost("03007778888", "ROUTE M2")
        check("simple gateway recovered: ROUTE works and delivery='sent'",
              d.get("action") == "route_changed"
              and any(o.get("delivery") == "sent"
                      for o in sget("/outbox")["outbox"]
                      if o["to_phone"] == "03007778888"))

        # --- 3. gateway-incoming, generic payloads, end-to-end REG ---
        MockSimpleHandler.received.clear()
        _, d = http_json("POST", SIMPLE_PORT, "/sms/gateway-incoming",
                         {"from": "03005556666", "message": "REG M3"})
        check("gateway-incoming generic {from, message} registers sender",
              d.get("action") == "registered" and d.get("source") == "gateway_webhook",
              str(d)[:120])
        check("gateway-incoming generic reply sent via simple mock",
              len(MockSimpleHandler.received) == 1
              and MockSimpleHandler.received[0]["json"].get("phone") == "03005556666")
        check("gateway-incoming response body contains the reply text",
              isinstance(d.get("reply"), str) and "registered for M-3" in d["reply"])
        _, d = http_json("POST", SIMPLE_PORT, "/sms/gateway-incoming",
                         {"sender": "03004445555", "body": "HELP"})
        check("gateway-incoming generic {sender, body} works",
              d.get("action") == "help", str(d)[:100])
        _, d = http_json("POST", SIMPLE_PORT, "/sms/gateway-incoming",
                         {"phone": "03003334444", "text": "REG M2"})
        check("gateway-incoming generic {phone, text} works",
              d.get("action") == "registered", str(d)[:100])
        # Plain-text body, not JSON at all.
        code, d = http_json("POST", SIMPLE_PORT, "/sms/gateway-incoming",
                            raw="From: 03002223333 REG M3")
        check("gateway-incoming plain-text 'From:' body registers sender",
              code == 200 and d.get("action") == "registered", f"{code} {str(d)[:120]}")
        # sms-gate shape still works in simple mode.
        _, d = http_json("POST", SIMPLE_PORT, "/sms/gateway-incoming",
                         {"event": "sms:received",
                          "payload": {"sender": "+923001112222", "message": "REG M3"}})
        check("gateway-incoming sms-gate shape still works in simple mode",
              d.get("action") == "registered", str(d)[:100])
        # Unparsable webhook -> 400, nothing processed.
        code, _ = http_json("POST", SIMPLE_PORT, "/sms/gateway-incoming",
                            {"event": "sms:received", "payload": {}})
        check("gateway-incoming unparsable payload -> 400", code == 400, f"got {code}")

        # --- 4. default (sms-gate) mode is unchanged ---
        MockSmsGateHandler.received.clear()
        _, d = http_json("POST", SMS_GATE_PORT, "/sms/incoming",
                         {"from": "03001234567", "to": GATEWAY_NUMBER, "body": "REG M3"})
        check("default sms-gate mode REG still works",
              d.get("action") == "registered", d.get("action"))
        posts = MockSmsGateHandler.received
        check("default sms-gate mode still uses textMessage/phoneNumbers",
              len(posts) == 1
              and posts[0]["json"].get("textMessage", {}).get("text") == d["reply"]
              and posts[0]["json"].get("phoneNumbers") == ["+923001234567"],
              str(posts[:1])[:140])
    finally:
        for proc in (proc_simple, proc_smsgate):
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except Exception:
                    pass
        simple_mock.shutdown()
        smsgate_mock.shutdown()
        for db in (db_simple.name, db_smsgate.name):
            try:
                os.unlink(db)
            except Exception:
                pass

    passed = sum(1 for r in results if r)
    print(f"\n{passed}/{len(results)} tests passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
