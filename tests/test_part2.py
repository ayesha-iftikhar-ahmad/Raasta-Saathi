#!/usr/bin/env python3
"""Automated tests for Raasta Saathi Part 2 — EMERGENCY flow, combined
with Part 1 (registration still works). Starts app.py on a temporary
port with a temporary SQLite DB, runs every required case, prints
PASS/FAIL per case with the exact reply, exits non-zero on any failure.

Run from the sms-system folder:
    python3 -m tests.test_part2
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(HERE, "app.py")
PORT = 18747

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
INVALID_CHOICE = ("Invalid choice. Please reply with a number from the list. "
                  "Ghalat choice. List mein se number se jawab dein.")
INVALID_KM = ("Invalid KM. Please send a KM number, e.g. 200. "
              "Ghalat KM. KM number bhejein, jaise 200.")
CANCELLED = "Cancelled. No alert was sent. Cancel ho gaya. Koi alert nahi bheja gaya."
NOT_REG = ("You are not registered. Send REG M3 to register. "
           "Aap register nahi hain. Register karne ke liye REG M3 bhejein.")
REG_OK_M3 = ("You are registered for M-3. Aap M-3 ke liye register ho gaye hain. "
             "You will receive alerts and you can send alerts. "
             "Aap alerts paayenge aur bhej bhi sakte hain. To stop, send STOP.")

def saved(route, km, en, ur, confirmed=False):
    if confirmed:
        return (f"Thank you. Your report is saved and CONFIRMED by a second report: "
                f"{en} at {km}KM on {route}. "
                f"Shukriya. Aapki report save ho gayi aur doosri report se confirm ho gayi: "
                f"{route} par {km}KM par {ur} hai. "
                f"Alert will be sent to {route} subscribers. "
                f"Alert {route} walon ko bheja jayega.")
    return (f"Thank you. Your report is saved: {en} at {km}KM on {route}. "
            f"Shukriya. Aapki report save ho gayi: {route} par {km}KM par {ur} hai. "
            f"Alert will be sent to {route} subscribers. "
            f"Alert {route} walon ko bheja jayega.")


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

def flow_state(phone):
    return get(f"/flow?phone={phone}")["flow"]["state"]

def main():
    db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db.close()
    proc = subprocess.Popen(
        [sys.executable, APP, "--port", str(PORT), "--db", db.name],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    results = []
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

        A = "03001234567"   # sender 1, M-3
        B = "03007654321"   # sender 2, M-3
        C = "03001112222"   # unregistered
        D = "03003334444"   # sender 3, for CLEAR / expiry tests

        # --- Part 1 still works ---
        check("Part1 REG M3 (A)", A, "REG M3", REG_OK_M3, "registered")
        check("Part1 REG M3 (B)", B, "REG M3", REG_OK_M3, "registered")

        # --- unregistered sender ---
        check("unregistered EMERGENCY rejected", C, "EMERGENCY", NOT_REG, "not_registered")
        ok = flow_state(C) == "idle"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: unregistered flow stays idle")

        # --- happy path, A ---
        check("EMERGENCY starts flow", A, "EMERGENCY", LOC_OPTS, "emergency_started")
        ok = flow_state(A) == "awaiting_location"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: state awaiting_location after EMERGENCY")
        check("invalid location 9 stays", A, "9", INVALID_CHOICE, "invalid_location_choice")
        ok = flow_state(A) == "awaiting_location"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: state still awaiting_location after bad choice")
        check("invalid location 'abc' stays", A, "abc", INVALID_CHOICE, "invalid_location_choice")
        check("valid location 2 -> M-3", A, "2", TYPE_OPTS, "location_chosen")
        ok = flow_state(A) == "awaiting_type"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: state awaiting_type after location 2")
        check("invalid type 9 stays", A, "9", INVALID_CHOICE, "invalid_type_choice")
        check("valid type 2 -> Accident", A, "2", ASK_KM, "type_chosen")
        ok = flow_state(A) == "awaiting_km"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: state awaiting_km after type 2")
        check("invalid km 'abc' stays", A, "abc", INVALID_KM, "invalid_km")
        check("invalid km 999 out of range stays", A, "999", INVALID_KM, "invalid_km")
        check("invalid km -5 stays", A, "-5", INVALID_KM, "invalid_km")
        check("valid km 200 completes, yellow", A, "200",
              saved("M-3", 200, "Accident", "accident"), "report_saved")
        ok = flow_state(A) == "idle"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: state idle after completion")
        reps = get("/reports")["reports"]
        ok = any(r["route"] == "M-3" and r["km"] == 200 and r["type"] == "ACC"
                 and r["status"] == "yellow" and r["reports_count"] == 1 for r in reps)
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: /reports has yellow ACC M-3 200 count 1: {reps}")

        # --- second sender, same place (km 201, within +-2) -> red/confirmed ---
        check("B EMERGENCY", B, "emergency", LOC_OPTS, "emergency_started")
        check("B location 2", B, "2", TYPE_OPTS, "location_chosen")
        check("B type 2", B, "2", ASK_KM, "type_chosen")
        check("B km 201 confirms red", B, "201",
              saved("M-3", 201, "Accident", "accident", confirmed=True), "report_confirmed")
        reps = get("/reports")["reports"]
        ok = any(r["route"] == "M-3" and r["type"] == "ACC" and r["status"] == "red"
                 and r["reports_count"] == 2 for r in reps)
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: /reports has red ACC count 2: {reps}")

        # --- wrong-route / out-of-range km: M-3 max is 230 ---
        check("D REG M3", D, "REG M3", REG_OK_M3, "registered")
        check("D EMERGENCY", D, "EMERGENCY", LOC_OPTS, "emergency_started")
        check("D location 2", D, "2", TYPE_OPTS, "location_chosen")
        check("D type 1 Fog", D, "1", ASK_KM, "type_chosen")
        check("D km 500 out of range for M-3", D, "500", INVALID_KM, "invalid_km")
        ok = flow_state(D) == "awaiting_km"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: D still awaiting_km after km 500")

        # --- CANCEL resets ---
        check("D CANCEL resets flow", D, "CANCEL", CANCELLED, "cancelled")
        ok = flow_state(D) == "idle"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: D idle after CANCEL")
        reps_before = len(get("/reports")["reports"])
        check("D hello after cancel -> unknown (no flow)", D, "hello",
              "If there is an emergency, write EMERGENCY. Agar emergency hai to EMERGENCY likhein.", "unknown")
        ok = len(get("/reports")["reports"]) == reps_before
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: no report created by CANCEL/hello")

        # --- REG mid-flow resets ---
        check("A EMERGENCY again", A, "EMERGENCY", LOC_OPTS, "emergency_started")
        check("A REG M3 mid-flow resets (already registered)", A, "REG M3",
              "You are already registered for M-3. Aap pehle se M-3 ke liye register hain.", "already_registered")
        ok = flow_state(A) == "idle"
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: A idle after REG mid-flow")

        # --- CLEAR ---
        check("D EMERGENCY for Fog report", D, "EMERGENCY", LOC_OPTS, "emergency_started")
        check("D location 2", D, "2", TYPE_OPTS, "location_chosen")
        check("D type 1", D, "1", ASK_KM, "type_chosen")
        check("D km 210 Fog saved", D, "210", saved("M-3", 210, "Fog", "dhund"), "report_saved")
        check("CLEAR without km asks for km", D, "CLEAR",
              "Send KM for Road Clear, e.g. CLEAR 200. Road Clear ke liye KM bhejein, jaise CLEAR 200.", "clear_needs_km")
        check("CLEAR 210 clears Fog", D, "CLEAR 210",
              "Road cleared for M-3 near 210KM. 1 hazard(s) cleared. M-3 par 210KM ke paas road saaf kar di gayi. 1 khatra/khatre saaf kar diye gaye.", "road_cleared")
        reps = get("/reports")["reports"]
        ok = not any(r["route"] == "M-3" and r["km"] == 210 and r["status"] in ("yellow", "red") for r in reps)
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: Fog 210 no longer active after CLEAR: {reps}")
        check("CLEAR 210 again -> none", D, "CLEAR 210",
              "No active hazard near 210KM on M-3. M-3 par 210KM ke paas koi active khatra nahi hai.", "road_cleared")

        # --- expiry: insert an old report directly, verify it does NOT confirm ---
        conn = sqlite3.connect(db.name)
        old = time.time() - 46 * 60
        conn.execute(
            "INSERT INTO reports (sender_phone, route, km, type, created_epoch, created_at, reports_count, status) "
            "VALUES (?,?,?,?,?,?,1,'yellow')",
            (B, "M-3", 100, "FOG", old, "2020-01-01T00:00:00+00:00"))
        conn.commit(); conn.close()
        check("A EMERGENCY for expiry test", A, "EMERGENCY", LOC_OPTS, "emergency_started")
        check("A location 2", A, "2", TYPE_OPTS, "location_chosen")
        check("A type 1", A, "1", ASK_KM, "type_chosen")
        check("A km 100 -> NEW yellow, old expired does not confirm", A, "100",
              saved("M-3", 100, "Fog", "dhund"), "report_saved")
        reps = get("/reports")["reports"]
        ok = (any(r["km"] == 100 and r["status"] == "yellow" and r["reports_count"] == 1 for r in reps)
              and not any(r["km"] == 100 and r["status"] == "red" for r in reps))
        results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: old 46-min report did not confirm new one: {reps}")

        # --- persistence: flow + reports survive restart ---
        check("D EMERGENCY before restart", D, "EMERGENCY", LOC_OPTS, "emergency_started")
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
            ok = flow_state(D) == "awaiting_location"
            results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: flow state survives restart (D awaiting_location)")
            ok = any(r["route"] == "M-3" and r["status"] == "red" for r in get("/reports")["reports"])
            results.append(ok); print(f"{'PASS' if ok else 'FAIL'}: reports survive restart")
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
