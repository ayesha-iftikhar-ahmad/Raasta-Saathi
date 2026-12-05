#!/usr/bin/env python3
"""Automated tests for Raasta Saathi REAL-NUMBER gateway mode.

Starts app.py in REAL mode (GATEWAY_MODE=real) against a MOCK gateway
phone -- a tiny local HTTP server that pretends to be the sms-gate.app
" SMS Gateway" app on a gateway Android phone (POST /message, Basic
Auth, {"textMessage": {"text": ...}, "phoneNumbers": ["+92..."]}).
No real SMS is sent anywhere in these tests.

Also starts a second server in default SIMULATED mode and verifies it
sends nothing to the mock.

Run from the sms-system folder:
    python3 -m tests.test_real_gateway
"""
import base64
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
REAL_PORT = 18749
SIM_PORT = 18750
MOCK_PORT = 18751

GATEWAY_NUMBER = "03009990000"  # the gateway phone's own (test) number
MOCK_URL = f"http://127.0.0.1:{MOCK_PORT}/message"
GW_USER, GW_PASS = "gwuser", "gwpass"

ALERT_ACC_200 = ("EMERGENCY: Accident at 200KM on M-3. "
                 "M-3 par 200KM par accident hai. Slow down. Ahista ho jayein.")
CONF_ACC_200 = ("CONFIRMED: Accident at 200KM on M-3. "
                "M-3 par 200KM par accident hai — tasdeeq ho gayi. "
                "Slow down. Ahista ho jayein.")
NHMP_200 = "M3 200KM par accident hai"


# ---------------------------------------------------------------- mock gateway phone
class MockGatewayHandler(BaseHTTPRequestHandler):
    received = []          # list of dicts: {path, auth, json}
    fail = False           # when True, answer 500 instead of 202

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            payload = {"_unparsable": raw.decode("utf-8", "replace")}
        MockGatewayHandler.received.append({
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "json": payload,
        })
        if MockGatewayHandler.fail:
            data = json.dumps({"error": "mock gateway down"}).encode()
            self.send_response(500)
        else:
            data = json.dumps({"id": "mock-1", "status": "queued"}).encode()
            self.send_response(202)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def posts_to(phone_e164, text=None):
    """Mock posts whose phoneNumbers contain phone_e164 (and text matches)."""
    out = []
    for r in MockGatewayHandler.received:
        nums = r["json"].get("phoneNumbers") or []
        if phone_e164 in nums:
            msg = (r["json"].get("textMessage") or {}).get("text", "")
            if text is None or msg == text:
                out.append(r)
    return out


# ---------------------------------------------------------------- helpers
def http_json(method, port, path, payload=None, timeout=10):
    url = f"http://127.0.0.1:{port}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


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

    mock = ThreadingHTTPServer(("127.0.0.1", MOCK_PORT), MockGatewayHandler)
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    real_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    real_db.close()
    sim_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    sim_db.close()
    real_proc = sim_proc = None
    try:
        real_env = {
            "GATEWAY_MODE": "real",
            "SMS_SYSTEM_NUMBER": GATEWAY_NUMBER,
            "SMS_GATEWAY_SEND_URL": MOCK_URL,
            "SMS_GATEWAY_USER": GW_USER,
            "SMS_GATEWAY_PASS": GW_PASS,
            "SMS_GATEWAY_TIMEOUT": "5",
        }
        real_proc = start_app(REAL_PORT, real_db.name, real_env)
        sim_proc = start_app(SIM_PORT, sim_db.name, {})

        def rpost(phone, body, path="/sms/incoming"):
            _, d = http_json("POST", REAL_PORT, path,
                             {"from": phone, "to": GATEWAY_NUMBER, "body": body})
            return d

        def rget(path):
            _, d = http_json("GET", REAL_PORT, path)
            return d

        def spost(phone, body):
            _, d = http_json("POST", SIM_PORT, "/sms/incoming",
                             {"from": phone, "to": "7246", "body": body})
            return d

        # --- 1. /gateway-status in real mode: no password leak ---
        st = rget("/gateway-status")
        check("real /gateway-status mode=real", st.get("mode") == "real", str(st))
        check("real /gateway-status system_number=gateway number",
              st.get("system_number") == GATEWAY_NUMBER)
        check("real /gateway-status gateway_configured",
              st.get("gateway_configured") is True)
        check("real /gateway-status never leaks the password",
              GW_PASS not in json.dumps(st) and "gateway_pass" not in json.dumps(st).lower())
        check("real /gateway-status gateway_user_set, no password field",
              st.get("gateway_user_set") is True and "gateway_password" not in st)

        # --- 2. REG in real mode goes through the mock gateway phone ---
        MockGatewayHandler.received.clear()
        d = rpost("03001234567", "REG M3")
        check("real REG M3 registered", d.get("action") == "registered", d.get("action"))
        posts = posts_to("+923001234567")
        check("mock gateway got exactly 1 POST for the REG reply",
              len(posts) == 1, f"got {len(posts)}")
        if posts:
            p = posts[0]
            check("mock POST path is /message", p["path"] == "/message", p["path"])
            check("mock POST uses Basic Auth with gateway user",
                  p["auth"] == "Basic " + base64.b64encode(
                      f"{GW_USER}:{GW_PASS}".encode()).decode())
            check("mock POST body is sms-gate.app format",
                  p["json"].get("textMessage", {}).get("text") == d["reply"]
                  and p["json"].get("phoneNumbers") == ["+923001234567"],
                  str(p["json"])[:120])
        ob = [o for o in rget("/outbox")["outbox"]
              if o["to_phone"] == "03001234567"]
        check("REG reply outbox delivery='sent'",
              ob and ob[0].get("delivery") == "sent", str(ob[:1]))

        # --- 3. Broadcast in real mode calls the gateway per recipient ---
        for phone in ("03007654321", "03001112222"):
            rpost(phone, "REG M3")
        MockGatewayHandler.received.clear()
        # A completes EMERGENCY -> 2 (M-3) -> 2 (Accident) -> 200
        rpost("03001234567", "EMERGENCY")
        rpost("03001234567", "2")
        rpost("03001234567", "2")
        d = rpost("03001234567", "200")
        check("real flow report_saved", d.get("action") == "report_saved")
        check("mock got alert SMS to B (+923007654321)",
              len(posts_to("+923007654321", ALERT_ACC_200)) == 1)
        check("mock got alert SMS to C (+923001112222)",
              len(posts_to("+923001112222", ALERT_ACC_200)) == 1)
        check("mock got NO alert SMS to A (the sender)",
              len(posts_to("+923001234567", ALERT_ACC_200)) == 0)
        check("broadcast outbox delivery='sent'",
              all(o.get("delivery") == "sent"
                  for o in rget("/outbox")["outbox"] if o["kind"] == "alert"))

        # --- 4. Confirmation: CONFIRMED alert via gateway; NHMP NOT sent ---
        MockGatewayHandler.received.clear()
        rpost("03007654321", "EMERGENCY")
        rpost("03007654321", "2")
        rpost("03007654321", "2")
        d = rpost("03007654321", "201")
        check("real flow report_confirmed", d.get("action") == "report_confirmed")
        check("mock got CONFIRMED alert to A",
              len(posts_to("+923001234567", CONF_ACC_200)) == 1)
        check("mock got CONFIRMED alert to C",
              len(posts_to("+923001112222", CONF_ACC_200)) == 1)
        check("mock got NO SMS to 130 (NHMP is logged only, never sent)",
              len(posts_to("130")) == 0
              and not any(NHMP_200 == ((r["json"].get("textMessage") or {}).get("text"))
                          for r in MockGatewayHandler.received))
        fw = [o for o in rget("/outbox")["outbox"] if o["kind"] == "nhmp_forward"]
        check("NHMP forward logged, delivery='simulated' (not sent)",
              len(fw) == 1 and fw[0].get("delivery") == "simulated", str(fw[:1]))

        # --- 5. Gateway webhook shape: sms-gate.app sms:received ---
        MockGatewayHandler.received.clear()
        _, d = http_json("POST", REAL_PORT, "/sms/gateway-incoming",
                         {"event": "sms:received",
                          "payload": {"sender": "+923005556666",
                                      "message": "REG M3"}})
        check("gateway-incoming webhook registers the sender",
              d.get("action") == "registered" and d.get("source") == "gateway_webhook",
              str(d)[:120])
        check("webhook reply sent via mock gateway to the sender",
              len(posts_to("+923005556666")) == 1)
        # Flat variant too.
        _, d = http_json("POST", REAL_PORT, "/sms/gateway-incoming",
                         {"from": "03004445555", "body": "HELP"})
        check("gateway-incoming flat {from, body} works",
              d.get("action") == "help", str(d)[:100])
        # Unparsable webhook -> 400, nothing processed.
        code, _ = http_json("POST", REAL_PORT, "/sms/gateway-incoming",
                            {"event": "sms:received", "payload": {}})
        check("gateway-incoming unparsable payload -> 400", code == 400, f"got {code}")

        # --- 6. Gateway failure: reply still returned, failure logged, never "sent" ---
        MockGatewayHandler.fail = True
        try:
            d = rpost("03007778888", "REG M3")
            check("gateway-down REG still returns registered reply",
                  d.get("action") == "registered", d.get("action"))
            ob = [o for o in rget("/outbox")["outbox"]
                  if o["to_phone"] == "03007778888"]
            check("gateway-down outbox delivery starts with 'failed'",
                  ob and str(ob[0].get("delivery", "")).startswith("failed"),
                  str(ob[:1]))
            st = rget("/gateway-status")
            check("gateway-down /gateway-status failed>=1, last_ok False",
                  st.get("failed", 0) >= 1 and st.get("last_ok") is False, str(st))
        finally:
            MockGatewayHandler.fail = False
        # Recovery: next SMS sends again.
        d = rpost("03007778888", "ROUTE M2")
        check("gateway recovered: ROUTE works and delivery='sent'",
              d.get("action") == "route_changed"
              and any(o.get("delivery") == "sent"
                      for o in rget("/outbox")["outbox"]
                      if o["to_phone"] == "03007778888"))

        # --- 7. Simulated mode (default env): nothing reaches the mock ---
        MockGatewayHandler.received.clear()
        d = spost("03001234567", "REG M3")
        check("simulated REG still works", d.get("action") == "registered")
        _, sst = http_json("GET", SIM_PORT, "/gateway-status")
        check("simulated /gateway-status mode=simulated",
              sst.get("mode") == "simulated", str(sst))
        check("simulated gateway_configured False",
              sst.get("gateway_configured") is False)
        check("simulated mode sent NOTHING to the mock gateway",
              len(MockGatewayHandler.received) == 0,
              f"got {len(MockGatewayHandler.received)}")
        _, sob = http_json("GET", SIM_PORT, "/outbox")
        check("simulated outbox delivery='simulated'",
              sob["outbox"] and sob["outbox"][0].get("delivery") == "simulated")
    finally:
        for proc in (real_proc, sim_proc):
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except Exception:
                    pass
        mock.shutdown()
        for db in (real_db.name, sim_db.name):
            try:
                os.unlink(db)
            except Exception:
                pass

    passed = sum(1 for r in results if r)
    print(f"\n{passed}/{len(results)} tests passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
