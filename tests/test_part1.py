#!/usr/bin/env python3
"""Automated tests for Raasta Saathi Part 1 — SMS Gateway + Registration.

Starts app.py on a temporary port with a temporary SQLite DB, runs
every required case, prints PASS/FAIL per case with the exact reply,
exits non-zero on any failure.

Run from the sms-system folder:
    python3 -m tests.test_part1
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(HERE, "app.py")
PORT = 18746

REG_OK = ("You are registered for M-3. Aap M-3 ke liye register ho gaye hain. "
          "You will receive alerts and you can send alerts. "
          "Aap alerts paayenge aur bhej bhi sakte hain. To stop, send STOP.")
REG_OK_M2 = REG_OK.replace("M-3", "M-2")
ALREADY_M3 = ("You are already registered for M-3. "
              "Aap pehle se M-3 ke liye register hain.")
ROUTE_M2 = "Your route is now M-2. Aapka route ab M-2 hai."
STOP_MSG = ("You are unsubscribed. You will receive no more alerts. "
            "Aap unsubscribe ho gaye hain. Aap ko ab koi alert nahi milega. "
            "To register again, send REG M3.")
INVALID_PHONE = ("Invalid number. Please use a Pakistani mobile number starting with 03. "
                 "Ghalat number. Baraye meherbani 03 se shuru hone wala Pakistani number istemal karein.")
INVALID_ROUTE = ("Invalid route. Valid routes: M-1, M-2, M-3, M-4, M-5, M-11. "
                 "Ghalat route. Sahi routes: M-1, M-2, M-3, M-4, M-5, M-11.")
HELP_MSG = ("Send REG M3 to register. Send ROUTE M2 to change route. Send STOP to stop. "
            "Register karne ke liye REG M3 bhejein. "
            "Route badalne ke liye ROUTE M2 bhejein. "
            "Band karne ke liye STOP bhejein.")
UNKNOWN_MSG = ("If there is an emergency, write EMERGENCY. "
               "Agar emergency hai to EMERGENCY likhein.")


def post(phone, body):
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/sms/incoming",
        data=json.dumps({"from": phone, "to": "7246", "body": body}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())

def get(path):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=5) as r:
        return json.loads(r.read().decode())

def main():
    db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db.close()
    proc = subprocess.Popen(
        [sys.executable, APP, "--port", str(PORT), "--db", db.name],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    results = []
    try:
        # wait for server
        for _ in range(50):
            try:
                get("/health")
                break
            except Exception:
                time.sleep(0.1)
        else:
            print("FAIL: server did not start")
            return 1

        def check(name, phone, body, expected_reply, expected_action=None):
            d = post(phone, body)
            ok = d.get("reply") == expected_reply
            if expected_action:
                ok = ok and d.get("action") == expected_action
            results.append(ok)
            print(f"{'PASS' if ok else 'FAIL'}: {name}")
            print(f"    sent: {phone!r} -> {body!r}")
            print(f"    reply: {d.get('reply')!r}")
            if not ok:
                print(f"    expected: {expected_reply!r} (action {expected_action}) "
                      f"got action {d.get('action')!r}")
            return ok

        A = "03001234567"
        B = "03007654321"

        check("REG M3 success", A, "REG M3", REG_OK, "registered")
        check("duplicate REG same route", A, "REG M3", ALREADY_M3, "already_registered")
        check("REG variant M-3 + extra word, other phone", B, "reg m-3 driver", REG_OK, "registered")
        check("ROUTE M2 change", A, "ROUTE M2", ROUTE_M2, "route_changed")
        check("ROUTE back to M3 (for later checks)", A, "ROUTE M3",
              "Your route is now M-3. Aapka route ab M-3 hai.", "route_changed")
        check("STOP", A, "STOP", STOP_MSG, "stop")
        # subscriber list: A stopped, B active on M-3
        subs = get("/subscribers")["subscribers"]
        ok = (any(s["phone_number"] == B and s["route"] == "M-3" and s["status"] == "active" for s in subs)
              and any(s["phone_number"] == A and s["status"] == "stopped" for s in subs))
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}: /subscribers shows A stopped, B active M-3: {subs}")
        check("START re-registers on old route", A, "START", REG_OK, "start")
        check("invalid phone", "12345", "REG M3", INVALID_PHONE, "invalid_phone")
        check("invalid phone (UK number)", "+447700900123", "REG M3", INVALID_PHONE, "invalid_phone")
        check("invalid route REG M9", B, "REG M9", INVALID_ROUTE, "invalid_route")
        check("invalid route REG (no route)", B, "REG", INVALID_ROUTE, "invalid_route")
        check("HELP", B, "HELP", HELP_MSG, "help")
        check("unknown message hello", B, "hello", UNKNOWN_MSG, "unknown")
        check("empty message", B, "", UNKNOWN_MSG, "unknown")
        check("ROUTE while unregistered (new phone)", "03009998888", "ROUTE M2",
              "You are not registered. Send REG M3 to register. "
              "Aap register nahi hain. Register karne ke liye REG M3 bhejein.",
              "not_registered")

        # persistence: restart server on same DB, subscribers must survive
        proc.terminate()
        proc.wait(timeout=5)
        proc2 = subprocess.Popen(
            [sys.executable, APP, "--port", str(PORT), "--db", db.name],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                try:
                    get("/health")
                    break
                except Exception:
                    time.sleep(0.1)
            subs2 = get("/subscribers")["subscribers"]
            ok = any(s["phone_number"] == A and s["status"] == "active" for s in subs2)
            results.append(ok)
            print(f"{'PASS' if ok else 'FAIL'}: persistence across restart: {subs2}")
            # outbox has entries
            out = get("/outbox")
            ok = out["count"] >= 10
            results.append(ok)
            print(f"{'PASS' if ok else 'FAIL'}: /outbox has >=10 replies (got {out['count']})")
        finally:
            proc2.terminate()
            proc2.wait(timeout=5)
        # prevent outer finally double-terminating a dead proc
        proc = proc2
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            pass
        try:
            os.unlink(db.name)
        except Exception:
            pass

    passed = sum(1 for r in results if r)
    print(f"\n{passed}/{len(results)} tests passed")
    return 0 if passed == len(results) else 1

if __name__ == "__main__":
    sys.exit(main())
