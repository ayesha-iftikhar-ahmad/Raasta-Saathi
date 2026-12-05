#!/usr/bin/env python3
"""Automated tests for Raasta Saathi Part 3 — Broadcast, combined with
Parts 1+2. Starts app.py on a temporary port with a temporary SQLite DB,
runs every required case, prints PASS/FAIL per case, exits non-zero on
any failure.

Run from the sms-system folder:
    python3 -m tests.test_part3
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(HERE, "app.py")
PORT = 18748

REG_OK = lambda r: (
    f"You are registered for {r}. Aap {r} ke liye register ho gaye hain. "
    "You will receive alerts and you can send alerts. "
    "Aap alerts paayenge aur bhej bhi sakte hain. To stop, send STOP.")
LOC_OPTS = (
    "Choose location / Jagah chunein:\n"
    "1 - M-2 Lahore-Islamabad\n"
    "2 - M-3 Lahore-Abdul Hakeem\n"
    "3 - M-1 Peshawar-Islamabad\n"
    "4 - M-4 Faisalabad-Multan\n"
    "5 - M-5 Multan-Sukkur\n"
    "6 - M-11 Lahore-Sialkot\n"
    "Reply with the number. Number se jawab dein."
)
TYPE_OPTS = (
    "Choose emergency / Emergency chunein:\n"
    "1 - Fog / Dhund\n"
    "2 - Accident / Haadsa\n"
    "3 - Broken Truck / Kharab Truck\n"
    "4 - Animal / Janwar\n"
    "5 - Road Closed / Road Band\n"
    "Reply with the number. Number se jawab dein."
)
ASK_KM = "Send KM, e.g. 200. KM bhejein, jaise 200."
ALERT_ACC_200 = ("EMERGENCY: Accident at 200KM on M-3. "
                 "M-3 par 200KM par accident hai. Slow down. Ahista ho jayein.")
CONF_ACC_200 = ("CONFIRMED: Accident at 200KM on M-3. "
                "M-3 par 200KM par accident hai — tasdeeq ho gayi. "
                "Slow down. Ahista ho jayein.")
CLEAR_200 = "CLEAR: Road is clear at 200KM on M-3. M-3 par 200KM par road saaf hai."
NHMP_200 = "M3 200KM par accident hai"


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


def outbox_to(phone, kind=None):
    rows = [o for o in get("/outbox")["outbox"] if o["to_phone"] == phone]
    if kind:
        rows = [o for o in rows if o["kind"] == kind]
    return rows


def main():
    db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db.close()
    proc = subprocess.Popen(
        [sys.executable, APP, "--port", str(PORT), "--db", db.name],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        print(f"{'PASS' if ok else 'FAIL'}: {name} {detail}")

    def do_flow(phone, loc, typ, km):
        post(phone, "EMERGENCY")
        post(phone, str(loc))
        post(phone, str(typ))
        return post(phone, str(km))

    try:
        for _ in range(50):
            try:
                get("/health")
                break
            except Exception:
                time.sleep(0.1)
        else:
            print("FAIL: server did not start")
            return 1

        # Phones: A,B,C on M-3 (A = sender 1, B = sender 2, C = receiver only)
        # D on M-2 (wrong route), E on M-3 then STOPped, F unregistered.
        A, B, C, D, E, F = ("03001234567", "03007654321", "03001112222",
                            "03003334444", "03005556666", "03009998888")
        for phone, route in [(A, "M-3"), (B, "M-3"), (C, "M-3"), (D, "M-2"), (E, "M-3")]:
            d = post(phone, f"REG {route}")
            check(f"REG {route} ({phone})", d["reply"] == REG_OK(route), d["action"])
        # E stops, so must never receive an alert.
        d = post(E, "STOP")
        check("E STOP", d["action"] == "stop")
        check("E is stopped in /subscribers",
              any(s["phone_number"] == E and s["status"] == "stopped"
                  for s in get("/subscribers")["subscribers"]))

        # --- 1. Yellow report broadcasts to all active same-route, excluding sender ---
        d = do_flow(A, 2, 2, 200)  # M-3, Accident, km 200
        check("A report_saved", d["action"] == "report_saved", d["reply"][:40])
        check("B got yellow ALERT (kind alert)",
              any(o["body"] == ALERT_ACC_200 for o in outbox_to(B, "alert")))
        check("C got yellow ALERT (kind alert)",
              any(o["body"] == ALERT_ACC_200 for o in outbox_to(C, "alert")))
        check("A (sender) got NO alert on first report",
              not outbox_to(A, "alert") and not outbox_to(A, "alert_confirmed"))
        check("D (M-2, wrong route) got NO alert",
              not outbox_to(D, "alert") and not outbox_to(D, "alert_confirmed"))
        check("E (stopped) got NO alert",
              not outbox_to(E, "alert") and not outbox_to(E, "alert_confirmed"))
        check("F (unregistered) got NO alert",
              not outbox_to(F, "alert") and not outbox_to(F, "alert_confirmed"))
        check("No NHMP forward on yellow",
              not get("/nhmp-forwards")["nhmp_forwards"]
              and not outbox_to("130", "nhmp_forward"))
        reps = get("/reports")["reports"]
        rep = next((r for r in reps if r["route"] == "M-3" and r["km"] == 200), None)
        check("/reports shows broadcast_recipients=2, to B+C",
              rep is not None and rep["broadcast_recipients"] == 2
              and sorted(rep["broadcast_to"]) == sorted([B, C]), str(rep))

        # --- 2. Second sender confirms -> CONFIRMED broadcast to all, incl. first sender ---
        d = do_flow(B, 2, 2, 201)  # same place +-2km
        check("B report_confirmed", d["action"] == "report_confirmed", d["reply"][:40])
        check("A (first sender) got CONFIRMED alert",
              any(o["body"] == CONF_ACC_200 for o in outbox_to(A, "alert_confirmed")))
        check("C got CONFIRMED alert",
              any(o["body"] == CONF_ACC_200 for o in outbox_to(C, "alert_confirmed")))
        check("B (second sender) got NO confirmed alert",
              not outbox_to(B, "alert_confirmed"))
        check("D got NO confirmed alert", not outbox_to(D, "alert_confirmed"))
        check("E got NO confirmed alert", not outbox_to(E, "alert_confirmed"))
        # NHMP forward only now, on red.
        fw = get("/nhmp-forwards")["nhmp_forwards"]
        check("NHMP forward logged once on red",
              len(fw) == 1 and fw[0]["to_phone"] == "130"
              and fw[0]["body"] == NHMP_200 and fw[0]["route"] == "M-3"
              and fw[0]["km"] == 200, str(fw))
        check("NHMP outbox entry to 130",
              any(o["body"] == NHMP_200 for o in outbox_to("130", "nhmp_forward")))
        reps = get("/reports")["reports"]
        rep = next((r for r in reps if r["route"] == "M-3" and r["km"] == 200), None)
        check("/reports red, count 2, broadcast kinds alert+alert_confirmed",
              rep is not None and rep["status"] == "red" and rep["reports_count"] == 2
              and set(rep["broadcast_kinds"]) == {"alert", "alert_confirmed"}, str(rep))

        # --- 3. CLEAR broadcasts a clear update to the route ---
        d = post(A, "CLEAR 200")
        check("CLEAR 200 road_cleared", d["action"] == "road_cleared", d["reply"][:40])
        for phone in (A, B, C):
            check(f"{phone} got CLEAR broadcast",
                  any(o["body"] == CLEAR_200 for o in outbox_to(phone, "alert_clear")))
        check("D got NO clear broadcast", not outbox_to(D, "alert_clear"))
        check("E got NO clear broadcast", not outbox_to(E, "alert_clear"))

        # --- 4. A different hazard type broadcasts its own text, same rules ---
        d = do_flow(C, 2, 1, 100)  # M-3, Fog, km 100; C is sender, A+B receive
        fog = ("EMERGENCY: Fog at 100KM on M-3. M-3 par 100KM par dhund hai. "
               "Slow down. Ahista ho jayein.")
        check("C Fog report_saved", d["action"] == "report_saved")
        check("A got Fog alert", any(o["body"] == fog for o in outbox_to(A, "alert")))
        check("B got Fog alert", any(o["body"] == fog for o in outbox_to(B, "alert")))
        check("C (sender) got NO Fog alert",
              not any(o["body"] == fog for o in outbox_to(C, "alert")))
        check("D got NO Fog alert", not any(o["body"] == fog for o in outbox_to(D, "alert")))

        # --- 5. Outbox totals are exact for the alert kinds ---
        total_alerts = len([o for o in get("/outbox")["outbox"]
                            if o["kind"] in ("alert", "alert_confirmed", "alert_clear")])
        # yellow ACC:2 + confirmed ACC:2 + clear:3 + yellow Fog:2 = 9
        check("outbox broadcast total is exactly 9", total_alerts == 9, f"got {total_alerts}")

        # --- 6. Broadcast state survives restart ---
        proc.terminate(); proc.wait(timeout=5)
        proc2 = subprocess.Popen(
            [sys.executable, APP, "--port", str(PORT), "--db", db.name],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    get("/health"); break
                except Exception:
                    time.sleep(0.1)
            check("outbox survives restart (9 broadcasts still there)",
                  len([o for o in get("/outbox")["outbox"]
                       if o["kind"] in ("alert", "alert_confirmed", "alert_clear")]) == 9)
            check("NHMP forward survives restart",
                  len(get("/nhmp-forwards")["nhmp_forwards"]) == 1)
        finally:
            proc2.terminate(); proc2.wait(timeout=5)
        proc = proc2
    finally:
        try:
            proc.terminate(); proc.wait(timeout=5)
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
