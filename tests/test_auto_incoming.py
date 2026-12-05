#!/usr/bin/env python3
"""Tests for Raasta Saathi AUTOMATIC incoming SMS forwarding.

Two free forwarders that can feed POST /sms/gateway-incoming without
any laptop typing (the manual relay the user had to do on 2026-12-05):

1. bogkonstantin "Incoming SMS to URL forwarder" (free, open source,
   MIT, GitHub / F-Droid, NOT on Play Store). Default payload, from
   its README:
       {"from": "%from%", "text": "%text%",
        "sentStamp": %sentStamp%, "receivedStamp": %receivedStamp%,
        "sim": "%sim%"}
   i.e. sender in "from", message in "text", plus numeric epoch-ms
   stamps and a sim string. Extra fields must be ignored.
   Critical setting: enable "Local network mode" in the rule, or the
   app waits for a validated internet connection and never forwards
   on a hotspot / Wi-Fi with no upstream internet.

2. MacroDroid (free, Play Store, 5 macros free). Trigger: SMS
   Received (any sender). Action: HTTP Request, POST, JSON body:
       {"sender": "{sms_number}", "message": "{sms_message}"}
   i.e. sender in "sender", message in "message".

Both payloads must register a sender, run the full EMERGENCY flow,
and broadcast a real alert (via the mock Simple SMS Gateway) to a
second M-3 subscriber, with no /sms/incoming typing in between.
No real SMS is sent anywhere in these tests.

Run from the sms-system folder:
    python3 -m tests.test_auto_incoming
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

APP_PORT = 18771
MOCK_SIMPLE_PORT = 18772
GATEWAY_NUMBER = "03225928278"  # current gateway SIM (2026-12-05)
SIMPLE_URL = f"http://127.0.0.1:{MOCK_SIMPLE_PORT}/send-sms"


class MockSimpleHandler(BaseHTTPRequestHandler):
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
        MockSimpleHandler.received.append({
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "json": payload,
        })
        data = json.dumps({"status": "ok"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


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

    # --- unit: parse the two forwarder payloads exactly as sent ---
    from app import parse_gateway_webhook
    # bogkonstantin default template, verbatim (stamps are epoch ms).
    s, b = parse_gateway_webhook({
        "from": "03001234567", "text": "REG M3",
        "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
        "sim": "0"})
    check("parse bogkonstantin {from, text, sentStamp, receivedStamp, sim}",
          s == "03001234567" and b == "REG M3", f"{s!r} {b!r}")
    # bogkonstantin with +92 sender, as Android often reports it.
    s, b = parse_gateway_webhook({
        "from": "+923001234567", "text": "EMERGENCY",
        "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
        "sim": "1"})
    check("parse bogkonstantin +92 sender", s == "+923001234567" and b == "EMERGENCY",
          f"{s!r} {b!r}")
    # bogkonstantin with a custom template matching our /sms/incoming shape.
    s, b = parse_gateway_webhook({
        "from": "03001234567", "message": "REG M3",
        "sentStamp": 1768556698000})
    check("parse bogkonstantin custom template {from, message}",
          s == "03001234567" and b == "REG M3", f"{s!r} {b!r}")
    # MacroDroid magic-text body.
    s, b = parse_gateway_webhook({"sender": "03009998888", "message": "REG M3"})
    check("parse MacroDroid {sender, message}",
          s == "03009998888" and b == "REG M3", f"{s!r} {b!r}")
    s, b = parse_gateway_webhook({"sender": "03009998888", "message": "EMERGENCY"})
    check("parse MacroDroid EMERGENCY body",
          s == "03009998888" and b == "EMERGENCY", f"{s!r} {b!r}")

    mock = ThreadingHTTPServer(("127.0.0.1", MOCK_SIMPLE_PORT), MockSimpleHandler)
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db.close()
    proc = None
    try:
        proc = start_app(APP_PORT, db.name, {
            "GATEWAY_MODE": "real",
            "GATEWAY_TYPE": "simple",
            "SMS_SYSTEM_NUMBER": GATEWAY_NUMBER,
            "SMS_GATEWAY_SEND_URL": SIMPLE_URL,
            "SMS_GATEWAY_TIMEOUT": "5",
        })

        def webhook(payload):
            _, d = http_json("POST", APP_PORT, "/sms/gateway-incoming", payload)
            return d

        def sget(path):
            _, d = http_json("GET", APP_PORT, path)
            return d

        # --- bogkonstantin end-to-end: REG, then full EMERGENCY flow ---
        # No /sms/incoming call anywhere in this section: every step
        # arrives only via /sms/gateway-incoming, as a forwarder sends it.
        MockSimpleHandler.received.clear()
        d = webhook({"from": "03001234567", "text": "REG M3",
                     "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
                     "sim": "0"})
        check("bogkonstantin REG M3 registers via gateway-incoming",
              d.get("action") == "registered", str(d)[:120])
        check("bogkonstantin REG reply sent via Simple mock",
              len(MockSimpleHandler.received) == 1
              and MockSimpleHandler.received[0]["json"].get("phone") == "03001234567",
              str(MockSimpleHandler.received[:1]))
        # Second phone, same route, registered the MacroDroid way.
        d = webhook({"sender": "03007654321", "message": "REG M3"})
        check("MacroDroid REG M3 registers second phone",
              d.get("action") == "registered", str(d)[:120])
        # EMERGENCY flow, all four steps via bogkonstantin payloads.
        d = webhook({"from": "03001234567", "text": "EMERGENCY",
                     "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
                     "sim": "0"})
        check("bogkonstantin EMERGENCY gets location options",
              d.get("action") == "emergency_started", str(d)[:100])
        d = webhook({"from": "03001234567", "text": "2",
                     "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
                     "sim": "0"})
        check("bogkonstantin '2' location gets type options",
              d.get("action") == "location_chosen", str(d)[:100])
        d = webhook({"from": "03001234567", "text": "2",
                     "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
                     "sim": "0"})
        check("bogkonstantin '2' type asks for KM",
              d.get("action") == "type_chosen", str(d)[:100])
        MockSimpleHandler.received.clear()
        d = webhook({"from": "03001234567", "text": "200",
                     "sentStamp": 1768556698000, "receivedStamp": 1768556698100,
                     "sim": "0"})
        check("bogkonstantin '200' saves report",
              d.get("action") == "report_saved", str(d)[:120])
        # The broadcast alert must go to the OTHER M-3 phone via Simple
        # SMS Gateway, not to the sender.
        # The broadcast alert must go to the OTHER M-3 phone via Simple
        # SMS Gateway, not to the sender. Note: the '200' step sends
        # TWO SMS -- the "Thank you" reply to the sender AND the
        # broadcast alert -- so check the EMERGENCY: alert specifically.
        alerts = [p["json"] for p in MockSimpleHandler.received
                  if p["json"].get("message", "").startswith("EMERGENCY:")]
        check("broadcast alert sent via Simple mock to second phone only",
              len(alerts) == 1 and alerts[0].get("phone") == "03007654321",
              str(alerts))
        alert = [a.get("message", "") for a in alerts]
        check("broadcast text names Accident at 200KM on M-3",
              alert and "Accident at 200KM on M-3" in alert[0], str(alert[:1]))
        # MacroDroid flow step, after bogkonstantin registration: a
        # MacroDroid-forwarded EMERGENCY from the second phone works too.
        d = webhook({"sender": "03007654321", "message": "EMERGENCY"})
        check("MacroDroid EMERGENCY starts flow for second phone",
              d.get("action") == "emergency_started", str(d)[:100])
        # Subscribers / outbox prove the automatic path, no manual relay.
        subs = sget("/subscribers")["subscribers"]
        check("both phones are active M-3 subscribers",
              len([x for x in subs if x["route"] == "M-3"
                   and x["status"] == "active"]) == 2, str(subs))
        st = sget("/gateway-status")
        check("gateway-status: no failed sends in automatic flow",
              st.get("failed") == 0, str(st))
    finally:
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                pass
        mock.shutdown()
        try:
            os.unlink(db.name)
        except Exception:
            pass

    passed = sum(1 for r in results if r)
    print(f"\n{passed}/{len(results)} tests passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
