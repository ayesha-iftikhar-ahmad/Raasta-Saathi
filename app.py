#!/usr/bin/env python3
"""
Raasta Saathi — Parts 1+2+3: SMS Gateway + Registration + EMERGENCY flow + Broadcast
SOFTCOM '27, Jugaad 2.0. SMS-only system, NOT an app.

System number: 7246 (demo short code) in SIMULATED mode, or a REAL
Pakistani mobile number ([YOUR-GATEWAY-NUMBER]) in REAL mode — see
REAL_NUMBER_GATEWAY.md. One registration for everyone: anyone registered
can BOTH send and receive alerts. No separate sender/receiver signup.

This file uses ONLY the Python standard library (http.server + sqlite3).
No Flask, no Twilio, no internet needed.
The gateway is SIMULATED by default via POST /sms/incoming + the test
page (index.html). In REAL mode (GATEWAY_MODE=real) outgoing SMS are
sent through a gateway Android phone running the free "SMS Gateway"
(sms-gate.app) app on the same Wi-Fi, and incoming real SMS arrive via
its webhook to POST /sms/gateway-incoming. That is clearly labelled
everywhere.

Run:
    python3 app.py            # simulated mode, http://127.0.0.1:7246
    GATEWAY_MODE=real SMS_SYSTEM_NUMBER=03001234567 \
      SMS_GATEWAY_SEND_URL=http://192.168.1.10:8080/message \
      SMS_GATEWAY_USER=... SMS_GATEWAY_PASS=... \
      python3 app.py --host 0.0.0.0 --port 7246
    # Real mode: gateway phone must be on the same Wi-Fi as this server.
    # See REAL_NUMBER_GATEWAY.md for the full setup + test plan.

Endpoints:
    GET  /            -> test page (index.html)
    GET  /health      -> {"ok": true, ...}
    POST /sms/incoming  JSON {"from": "03001234567", "to": "7246", "body": "REG M3"}
                      -> {"ok": true, "reply": "<bilingual SMS>", ...}
                         The reply is also stored in the outbox.
    GET  /subscribers -> JSON list of active subscribers, grouped by route
                         Add ?format=html for a simple HTML table.
    GET  /outbox      -> JSON list of all SMS replies sent (newest first)
    GET  /gateway-status -> mode, system number, gateway URL (password
                         never shown), sent/failed counts from outbox
    POST /sms/gateway-incoming  webhook from the gateway phone
                         (sms-gate.app): {"event":"sms:received",
                         "payload":{"sender":"+923001234567",
                         "message":"REG M3"}} -- several payload shapes
                         accepted; processed exactly like /sms/incoming

Part 2 (BUILT): EMERGENCY flow state machine — see handle_emergency_flow()
and the flows/reports tables below.
Part 3 (BUILT): Broadcast — see broadcast_alert(), alert_text(),
alert_confirmed_text(), alert_clear_text(), forward_to_nhmp().
Broadcasts go only to ACTIVE subscribers on the SAME route, never to
stopped/unregistered/wrong-route numbers. Confirmed (red) reports are
also forwarded to NHMP 130 (simulated: logged in outbox + nhmp_forwards).
"""

import argparse
import base64
import json
import os
import re
import sqlite3
import sys
import threading
import time as _time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

SYSTEM_NUMBER = os.environ.get("SMS_SYSTEM_NUMBER", "7246").strip() or "7246"

# ---------------------------------------------------------------- gateway config
# Env vars only -- never hard-code a real phone number or password here.
# Simulated mode is the default, so Parts 1-3 tests and the test page
# keep working exactly as before with no env vars set.
GATEWAY_MODE = os.environ.get("GATEWAY_MODE", "simulated").strip().lower()
if GATEWAY_MODE not in ("simulated", "real"):
    GATEWAY_MODE = "simulated"
# Full send URL of the gateway phone, e.g. http://192.168.1.10:8080/message
# (Local Server mode of the sms-gate.app "SMS Gateway" app). For that
# app's cloud mode use https://api.sms-gate.app/3rdparty/v1/messages
GATEWAY_SEND_URL = os.environ.get("SMS_GATEWAY_SEND_URL", "").strip()
GATEWAY_USER = os.environ.get("SMS_GATEWAY_USER", "").strip()
GATEWAY_PASS = os.environ.get("SMS_GATEWAY_PASS", "").strip()
# Gateway type: "sms-gate" (default, sms-gate.app) or "simple"
# (Simple SMS Gateway, Play Store, free). Simple mode sends
# POST {"phone": "03001234567", "message": "<text>"} to
# SMS_GATEWAY_SEND_URL (e.g. http://172.20.10.2:8080/send-sms),
# with NO auth unless SMS_GATEWAY_USER/PASS are set.
# Simple SMS Gateway sends only -- it does NOT forward incoming
# SMS to the laptop (see REAL_NUMBER_GATEWAY.md §3A).
GATEWAY_TYPE = os.environ.get("GATEWAY_TYPE", "sms-gate").strip().lower()
if GATEWAY_TYPE not in ("sms-gate", "simple"):
    GATEWAY_TYPE = "sms-gate"
try:
    GATEWAY_TIMEOUT = float(os.environ.get("SMS_GATEWAY_TIMEOUT", "8") or 8)
except ValueError:
    GATEWAY_TIMEOUT = 8.0
# Set to "1" only if you deliberately want confirmed reports forwarded
# to NHMP 130 as a REAL SMS from the gateway SIM. Default: never.
GATEWAY_SEND_NHMP = os.environ.get("SMS_GATEWAY_SEND_NHMP", "").strip() == "1"
# Optional shared secret for POST /sms/gateway-incoming. If set, the
# gateway webhook must send ?secret=<value> or header X-Gateway-Secret.
GATEWAY_WEBHOOK_SECRET = os.environ.get("SMS_GATEWAY_WEBHOOK_SECRET", "").strip()

# Last gateway attempt, for GET /gateway-status (in-memory only).
_GATEWAY_STATE = {"last_check": None, "last_ok": None, "last_error": None}
_GATEWAY_LOCK = threading.Lock()

def to_e164(phone):
    """03001234567 -> +923001234567 (sms-gate.app wants E.164).
    '130' (NHMP) is returned unchanged -- it is not a mobile number."""
    if phone is None:
        return None
    s = str(phone).strip()
    if s == "130":
        return "130"
    n = normalize_phone(s)
    return "+92" + n[1:] if n else s
VALID_ROUTES = ["M-1", "M-2", "M-3", "M-4", "M-5", "M-11"]
# Approximate km ranges (labelled approximate in README / test page).
ROUTE_KM_MAX = {"M-1": 155, "M-2": 375, "M-3": 230, "M-4": 309, "M-5": 392, "M-11": 103}
# Location options shown after EMERGENCY (number -> route).
LOCATION_OPTIONS = {1: "M-2", 2: "M-3", 3: "M-1", 4: "M-4", 5: "M-5", 6: "M-11"}
LOCATION_LABELS = {
    1: "M-2 Lahore-Islamabad", 2: "M-3 Lahore-Abdul Hakeem",
    3: "M-1 Peshawar-Islamabad", 4: "M-4 Faisalabad-Multan",
    5: "M-5 Multan-Sukkur", 6: "M-11 Lahore-Sialkot",
}
# Emergency-type options (number -> code).
TYPE_OPTIONS = {1: "FOG", 2: "ACC", 3: "TRK", 4: "ANM", 5: "CLS"}
TYPE_INFO = {
    "FOG": {"en": "Fog", "ur": "dhund"},
    "ACC": {"en": "Accident", "ur": "accident"},
    "TRK": {"en": "Broken Truck", "ur": "kharab truck"},
    "ANM": {"en": "Animal", "ur": "janwar"},
    "CLS": {"en": "Road Closed", "ur": "road band"},
}
REPORT_EXPIRY_SECONDS = 45 * 60
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sms_system.db")

# ---------------------------------------------------------------- replies
# Exact bilingual wording agreed for Part 1. Keep these verbatim.

def reply_reg_success(route):
    return (
        f"You are registered for {route}. "
        f"Aap {route} ke liye register ho gaye hain. "
        "You will receive alerts and you can send alerts. "
        "Aap alerts paayenge aur bhej bhi sakte hain. "
        "To stop, send STOP."
    )

def reply_already_registered(route):
    return (
        f"You are already registered for {route}. "
        f"Aap pehle se {route} ke liye register hain."
    )

def reply_route_success(route):
    return (
        f"Your route is now {route}. "
        f"Aapka route ab {route} hai."
    )

def reply_stop():
    return (
        "You are unsubscribed. You will receive no more alerts. "
        "Aap unsubscribe ho gaye hain. Aap ko ab koi alert nahi milega. "
        "To register again, send REG M3."
    )

def reply_invalid_phone():
    return (
        "Invalid number. Please use a Pakistani mobile number starting with 03. "
        "Ghalat number. Baraye meherbani 03 se shuru hone wala Pakistani number istemal karein."
    )

def reply_invalid_route():
    return (
        "Invalid route. Valid routes: M-1, M-2, M-3, M-4, M-5, M-11. "
        "Ghalat route. Sahi routes: M-1, M-2, M-3, M-4, M-5, M-11."
    )

def reply_help():
    return (
        "Send REG M3 to register. Send ROUTE M2 to change route. Send STOP to stop. "
        "Register karne ke liye REG M3 bhejein. "
        "Route badalne ke liye ROUTE M2 bhejein. "
        "Band karne ke liye STOP bhejein."
    )

def reply_unknown():
    return (
        "If there is an emergency, write EMERGENCY. "
        "Agar emergency hai to EMERGENCY likhein."
    )

def reply_not_registered():
    return (
        "You are not registered. Send REG M3 to register. "
        "Aap register nahi hain. Register karne ke liye REG M3 bhejein."
    )

def reply_location_options():
    return (
        "Choose location / Jagah chunein:\n"
        "1 - M-2 Lahore-Islamabad\n"
        "2 - M-3 Lahore-Abdul Hakeem\n"
        "3 - M-1 Peshawar-Islamabad\n"
        "4 - M-4 Faisalabad-Multan\n"
        "5 - M-5 Multan-Sukkur\n"
        "6 - M-11 Lahore-Sialkot\n"
        "Reply with the number. Number se jawab dein."
    )

def reply_type_options():
    return (
        "Choose emergency / Emergency chunein:\n"
        "1 - Fog / Dhund\n"
        "2 - Accident / Haadsa\n"
        "3 - Broken Truck / Kharab Truck\n"
        "4 - Animal / Janwar\n"
        "5 - Road Closed / Road Band\n"
        "Reply with the number. Number se jawab dein."
    )

def reply_ask_km():
    return "Send KM, e.g. 200. KM bhejein, jaise 200."

def reply_invalid_choice():
    return (
        "Invalid choice. Please reply with a number from the list. "
        "Ghalat choice. List mein se number se jawab dein."
    )

def reply_invalid_km():
    return (
        "Invalid KM. Please send a KM number, e.g. 200. "
        "Ghalat KM. KM number bhejein, jaise 200."
    )

def reply_cancelled():
    return (
        "Cancelled. No alert was sent. "
        "Cancel ho gaya. Koi alert nahi bheja gaya."
    )

def reply_report_saved(route, km, type_code, confirmed=False):
    info = TYPE_INFO[type_code]
    if confirmed:
        return (
            f"Thank you. Your report is saved and CONFIRMED by a second report: "
            f"{info['en']} at {km}KM on {route}. "
            f"Shukriya. Aapki report save ho gayi aur doosri report se confirm ho gayi: "
            f"{route} par {km}KM par {info['ur']} hai. "
            f"Alert will be sent to {route} subscribers. "
            f"Alert {route} walon ko bheja jayega."
        )
    return (
        f"Thank you. Your report is saved: {info['en']} at {km}KM on {route}. "
        f"Shukriya. Aapki report save ho gayi: {route} par {km}KM par {info['ur']} hai. "
        f"Alert will be sent to {route} subscribers. "
        f"Alert {route} walon ko bheja jayega."
    )

def reply_ask_clear_km():
    return (
        "Send KM for Road Clear, e.g. CLEAR 200. "
        "Road Clear ke liye KM bhejein, jaise CLEAR 200."
    )

def reply_clear_done(route, km, count):
    return (
        f"Road cleared for {route} near {km}KM. {count} hazard(s) cleared. "
        f"{route} par {km}KM ke paas road saaf kar di gayi. {count} khatra/khatre saaf kar diye gaye."
    )

def reply_clear_none(route, km):
    return (
        f"No active hazard near {km}KM on {route}. "
        f"{route} par {km}KM ke paas koi active khatra nahi hai."
    )

# ---------------------------------------------------------------- Part 3: alert texts
# Exact bilingual wording for broadcast alerts (not replies to the sender).

def alert_text(route, km, type_code):
    info = TYPE_INFO[type_code]
    return (
        f"EMERGENCY: {info['en']} at {km}KM on {route}. "
        f"{route} par {km}KM par {info['ur']} hai. "
        "Slow down. Ahista ho jayein."
    )

def alert_confirmed_text(route, km, type_code):
    info = TYPE_INFO[type_code]
    return (
        f"CONFIRMED: {info['en']} at {km}KM on {route}. "
        f"{route} par {km}KM par {info['ur']} hai — tasdeeq ho gayi. "
        "Slow down. Ahista ho jayein."
    )

def alert_clear_text(route, km):
    return (
        f"CLEAR: Road is clear at {km}KM on {route}. "
        f"{route} par {km}KM par road saaf hai."
    )

def nhmp_text(route, km, type_code):
    """Short text forwarded to NHMP 130 on a confirmed report.
    Route without hyphen, exactly as specified: 'M3 200KM par accident hai'."""
    info = TYPE_INFO[type_code]
    return f"{route.replace('-', '')} {km}KM par {info['ur']} hai"

# ---------------------------------------------------------------- helpers

def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def normalize_phone(raw):
    """Return 11-digit 03xxxxxxxxx form, or None if not a Pakistani mobile.
    Accepts 03001234567, 0300-1234567, +923001234567, 923001234567."""
    if raw is None:
        return None
    s = str(raw).strip().replace(" ", "").replace("-", "")
    if s.startswith("+92"):
        s = "0" + s[3:]
    elif s.startswith("92") and len(s) == 12:
        s = "0" + s[2:]
    if re.fullmatch(r"03\d{9}", s):
        return s
    return None

def normalize_route(raw):
    """Accept M3, M-3, m-3, M 3 -> 'M-3', or None."""
    if raw is None:
        return None
    s = str(raw).strip().upper().replace(" ", "").replace("_", "-")
    if not s.startswith("M"):
        return None
    s = "M-" + s[1:].lstrip("-")
    return s if s in VALID_ROUTES else None

def get_db(path=DB_PATH):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(path=DB_PATH):
    conn = get_db(path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS subscribers (
            phone_number TEXT PRIMARY KEY,
            route TEXT NOT NULL,
            registered_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active'
        );
        CREATE TABLE IF NOT EXISTS outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            to_phone TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'reply'
        );
        CREATE TABLE IF NOT EXISTS flows (
            phone_number TEXT PRIMARY KEY,
            state TEXT NOT NULL DEFAULT 'idle',
            pending_route TEXT,
            pending_type TEXT,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_phone TEXT NOT NULL,
            route TEXT NOT NULL,
            km INTEGER NOT NULL,
            type TEXT NOT NULL,
            created_epoch REAL NOT NULL,
            created_at TEXT NOT NULL,
            reports_count INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'yellow'
        );
        CREATE TABLE IF NOT EXISTS inbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_phone TEXT NOT NULL,
            body TEXT NOT NULL,
            received_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS nhmp_forwards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER,
            to_phone TEXT NOT NULL DEFAULT '130',
            route TEXT NOT NULL,
            km INTEGER NOT NULL,
            type TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """)
    conn.commit()
    # Migration for DBs created by Parts 1+2: outbox had no report_id column.
    cols = [r[1] for r in conn.execute("PRAGMA table_info(outbox)").fetchall()]
    if "report_id" not in cols:
        conn.execute("ALTER TABLE outbox ADD COLUMN report_id INTEGER")
        conn.commit()
    cols = [r[1] for r in conn.execute("PRAGMA table_info(outbox)").fetchall()]
    if "delivery" not in cols:
        conn.execute("ALTER TABLE outbox ADD COLUMN delivery TEXT DEFAULT 'simulated'")
        conn.commit()
    conn.close()

# ---------------------------------------------------------------- core logic
# Pure functions (no HTTP) so tests can call them directly.

def send_sms_via_gateway(to_phone, text):
    """Send one REAL SMS through the gateway phone.
    sms-gate mode (default): POST <GATEWAY_SEND_URL> with Basic Auth and
    {"textMessage": {"text": ...}, "phoneNumbers": ["+92..."]}.
    simple mode (GATEWAY_TYPE=simple, Simple SMS Gateway app):
    POST <GATEWAY_SEND_URL> with
    {"phone": "03001234567", "message": "<text>"} and NO auth
    unless SMS_GATEWAY_USER/PASS are set.
    Returns (True, gateway_response) on any HTTP 2xx, else
    (False, error_detail). Never raises -- callers log the failure.
    Only called in real mode; simulated mode never reaches here."""
    if GATEWAY_MODE != "real" or not GATEWAY_SEND_URL:
        return False, "real mode not configured (GATEWAY_SEND_URL missing)"
    if GATEWAY_TYPE == "simple":
        # Simple SMS Gateway wants the plain 03xxxxxxxxx number.
        norm = normalize_phone(to_phone)
        phone = norm if norm else str(to_phone).strip()
        payload = {"phone": phone, "message": text}
    else:
        payload = {"textMessage": {"text": text},
                   "phoneNumbers": [to_e164(to_phone)]}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(GATEWAY_SEND_URL, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if GATEWAY_USER:
        creds = base64.b64encode(
            f"{GATEWAY_USER}:{GATEWAY_PASS}".encode("utf-8")).decode("ascii")
        req.add_header("Authorization", f"Basic {creds}")
    try:
        with urllib.request.urlopen(req, timeout=GATEWAY_TIMEOUT) as resp:
            resp_body = resp.read().decode("utf-8", "replace")
            if 200 <= resp.status < 300:
                with _GATEWAY_LOCK:
                    _GATEWAY_STATE.update({"last_check": utcnow(),
                                           "last_ok": True, "last_error": None})
                return True, resp_body[:200]
            with _GATEWAY_LOCK:
                _GATEWAY_STATE.update({"last_check": utcnow(), "last_ok": False,
                                       "last_error": f"HTTP {resp.status}"})
            return False, f"HTTP {resp.status}: {resp_body[:120]}"
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:120]
        except Exception:
            detail = ""
        with _GATEWAY_LOCK:
            _GATEWAY_STATE.update({"last_check": utcnow(), "last_ok": False,
                                   "last_error": f"HTTP {e.code}: {detail}"})
        return False, f"HTTP {e.code}: {detail}"
    except Exception as e:
        with _GATEWAY_LOCK:
            _GATEWAY_STATE.update({"last_check": utcnow(), "last_ok": False,
                                   "last_error": str(e)[:120]})
        return False, str(e)[:120]

def _deliver(to_phone, body):
    """Attempt real delivery. Returns the delivery status string stored
    in outbox.delivery: 'simulated' | 'sent' | 'failed: <detail>'.
    In simulated mode nothing is sent and this returns immediately."""
    if GATEWAY_MODE != "real":
        return "simulated"
    ok, detail = send_sms_via_gateway(to_phone, body)
    return "sent" if ok else f"failed: {detail}"[:140]

def _strip_from_prefix(body, sender):
    """SMS Forwarder template is 'From: <number> <message>' (or
    'From: <number>\\n<message>'). If the body starts with that
    prefix, split it into (sender, message)."""
    if not isinstance(body, str):
        return sender, body
    m = re.match(r"\s*From:\s*(\+?\d[\d\-]*)\s+(.*)$",
                 body, re.DOTALL | re.IGNORECASE)
    if m:
        num = re.sub(r"[\s\-]", "", m.group(1))
        rest = m.group(2).strip()
        if rest:
            return (sender or num), rest
    return sender, body


def parse_gateway_plain_text(raw):
    """Parse a non-JSON webhook body. Accepts 'From: <number> <message>'
    (SMS Forwarder template) or a bare message with no sender."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    if not isinstance(raw, str) or not raw.strip():
        return None, None
    sender, body = _strip_from_prefix(raw.strip(), None)
    return (sender or None), (body or None)


def parse_gateway_webhook(payload):
    """Extract (from_phone, body) from a gateway webhook payload.
    Accepts:
    - sms-gate.app: {"event":"sms:received",
      "payload":{"sender":"+92...","message":"REG M3"}}
    - generic / SMS Forwarder style flat JSON: {"from":...,"message":...},
      {"sender":...,"body":...}, {"phone":...,"text":...},
      {"from_phone":...,"content":...} and nested variants
      (message as {"text":..., "phoneNumber":...}).
    - plain-text body 'From: <number> <message>' (SMS Forwarder
      template) -- see parse_gateway_plain_text().
    Returns (None, None) if nothing usable is found."""
    if isinstance(payload, (bytes, str)):
        return parse_gateway_plain_text(payload)
    if not isinstance(payload, dict):
        return None, None
    inner = payload.get("payload")
    p = inner if isinstance(inner, dict) else payload
    # If the payload itself is a string, it is a plain-text body.
    if isinstance(p, (bytes, str)):
        return parse_gateway_plain_text(p)
    sender = None
    body = None
    # Message may be a nested dict {"text":..., "phoneNumber":...}.
    msg = p.get("message")
    if isinstance(msg, dict):
        body = (msg.get("text") or msg.get("body") or msg.get("content")
                or msg.get("message") or "")
        sender = (msg.get("phoneNumber") or msg.get("sender")
                  or msg.get("from") or msg.get("from_phone")
                  or msg.get("phone") or "")
    else:
        body = (p.get("message") or p.get("text") or p.get("body")
                or p.get("content") or p.get("sms") or p.get("msg") or "")
        sender = (p.get("sender") or p.get("phoneNumber") or p.get("from")
                  or p.get("from_phone") or p.get("phone")
                  or p.get("contact") or "")
    # Fall back to top-level fields when the payload was nested.
    if not body and isinstance(payload.get("body"), str):
        body = payload["body"]
    if not body and isinstance(payload.get("message"), str):
        body = payload["message"]
    if not sender and isinstance(payload.get("from"), str):
        sender = payload["from"]
    if not sender and isinstance(payload.get("sender"), str):
        sender = payload["sender"]
    # The body itself may carry the sender: 'From: 0300... REG M3'.
    sender, body = _strip_from_prefix(body, sender)
    return (sender or None), (body or None)

def gateway_status_dict(conn):
    """Status for GET /gateway-status. Password is NEVER included."""
    sent = failed = simulated = 0
    try:
        rows = conn.execute("SELECT delivery FROM outbox").fetchall()
        for r in rows:
            d = r[0] or "simulated"
            if d == "sent":
                sent += 1
            elif isinstance(d, str) and d.startswith("failed"):
                failed += 1
            else:
                simulated += 1
    except sqlite3.OperationalError:
        pass
    with _GATEWAY_LOCK:
        state = dict(_GATEWAY_STATE)
    return {
        "mode": GATEWAY_MODE,
        "gateway_type": GATEWAY_TYPE,
        "system_number": SYSTEM_NUMBER,
        "gateway_configured": bool(GATEWAY_SEND_URL),
        "gateway_send_url": GATEWAY_SEND_URL or None,
        "gateway_user_set": bool(GATEWAY_USER),
        "last_check": state["last_check"],
        "last_ok": state["last_ok"],
        "last_error": state["last_error"],
        "sent": sent,
        "failed": failed,
        "simulated": simulated,
        "note": ("REAL mode: outgoing SMS are sent through the gateway phone. "
                 "Check 'failed' -- a failed SMS was NOT sent."
                 if GATEWAY_MODE == "real" else
                 "SIMULATED mode: no real SMS is sent. Set GATEWAY_MODE=real "
                 "and SMS_GATEWAY_SEND_URL to send real SMS via a gateway phone. "
                 "See REAL_NUMBER_GATEWAY.md."),
    }

def log_outbox(conn, to_phone, body, kind="reply", report_id=None, deliver=True):
    """Log one outgoing SMS and, in real mode, actually send it through
    the gateway phone. report_id links a broadcast to its report
    (None for plain replies). outbox.delivery records the outcome:
    'simulated' | 'sent' | 'failed: <detail>'. If the gateway is
    unreachable the failure is logged and the caller still returns the
    reply -- the server never claims an SMS was sent when it was not.
    deliver=False logs only (used for NHMP 130 forwards, which are
    never sent as real SMS by default). Tolerates DBs without the
    new columns."""
    delivery = _deliver(to_phone, body) if deliver else "simulated"
    try:
        conn.execute(
            "INSERT INTO outbox (to_phone, body, created_at, kind, report_id, delivery) "
            "VALUES (?,?,?,?,?,?)",
            (to_phone, body, utcnow(), kind, report_id, delivery),
        )
    except sqlite3.OperationalError:
        try:
            conn.execute(
                "INSERT INTO outbox (to_phone, body, created_at, kind, report_id) "
                "VALUES (?,?,?,?,?)",
                (to_phone, body, utcnow(), kind, report_id),
            )
        except sqlite3.OperationalError:
            conn.execute(
                "INSERT INTO outbox (to_phone, body, created_at, kind) VALUES (?,?,?,?)",
                (to_phone, body, utcnow(), kind),
            )
    conn.commit()
    return delivery

def get_subscribers_by_route(conn, route):
    """Returns ACTIVE subscribers on a route (stopped/unregistered excluded)."""
    rows = conn.execute(
        "SELECT phone_number, route, registered_at FROM subscribers "
        "WHERE route = ? AND status = 'active' ORDER BY registered_at",
        (route,),
    ).fetchall()
    return [dict(r) for r in rows]

def broadcast_alert(conn, route, text, exclude_phone=None, kind="alert", report_id=None):
    """Part 3: send `text` to every ACTIVE subscriber on `route`,
    excluding `exclude_phone` (the reporter, who already got a reply).
    Wrong-route, stopped and unregistered numbers never receive it.
    Every delivery is logged in outbox (kind + report_id).
    Returns the list of recipient phone numbers."""
    recipients = []
    for sub in get_subscribers_by_route(conn, route):
        phone = sub["phone_number"]
        if exclude_phone is not None and phone == exclude_phone:
            continue
        log_outbox(conn, phone, text, kind=kind, report_id=report_id)
        recipients.append(phone)
    return recipients

def forward_to_nhmp(conn, report_id, route, km, type_code):
    """Forward a CONFIRMED (red) report to NHMP 130.
    Logged in outbox (to=130, kind=nhmp_forward) and in nhmp_forwards.
    By default NO real SMS is sent to 130 -- a test must not spam a
    real emergency helpline. Only if SMS_GATEWAY_SEND_NHMP=1 is it
    sent through the gateway phone like any other SMS."""
    text = nhmp_text(route, km, type_code)
    log_outbox(conn, "130", text, kind="nhmp_forward", report_id=report_id,
               deliver=GATEWAY_SEND_NHMP)
    conn.execute(
        "INSERT INTO nhmp_forwards (report_id, to_phone, route, km, type, body, created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (report_id, "130", route, km, type_code, text, utcnow()),
    )
    conn.commit()
    return text

# --- Part 2: EMERGENCY flow state machine -------------------------------

def get_flow(conn, phone):
    row = conn.execute(
        "SELECT * FROM flows WHERE phone_number = ?", (phone,)
    ).fetchone()
    return dict(row) if row else {"phone_number": phone, "state": "idle",
                                  "pending_route": None, "pending_type": None}

def set_flow(conn, phone, state, pending_route=None, pending_type=None):
    conn.execute(
        "INSERT INTO flows (phone_number, state, pending_route, pending_type, updated_at) "
        "VALUES (?,?,?,?,?) "
        "ON CONFLICT(phone_number) DO UPDATE SET state=excluded.state, "
        "pending_route=excluded.pending_route, pending_type=excluded.pending_type, "
        "updated_at=excluded.updated_at",
        (phone, state, pending_route, pending_type, utcnow()),
    )
    conn.commit()

def clear_flow(conn, phone):
    set_flow(conn, phone, "idle", None, None)

def prune_expired_reports(conn):
    """Mark reports older than 45 min as expired so they never confirm."""
    import time as _time
    cutoff = _time.time() - REPORT_EXPIRY_SECONDS
    conn.execute(
        "UPDATE reports SET status='expired' "
        "WHERE status IN ('yellow','red') AND created_epoch < ?",
        (cutoff,),
    )
    conn.commit()

def find_matching_report(conn, route, type_code, km):
    prune_expired_reports(conn)
    rows = conn.execute(
        "SELECT * FROM reports WHERE route=? AND type=? AND status IN ('yellow','red') "
        "AND ABS(km - ?) <= 2 ORDER BY ABS(km - ?) ASC",
        (route, type_code, km, km),
    ).fetchall()
    return dict(rows[0]) if rows else None

def complete_report(conn, phone, route, km, type_code):
    """Save a report; confirm (red) if a DIFFERENT sender already reported
    the same route/type/km (+-2km) within 45 min.
    Returns (reply, action, report_id, canonical_km) — the canonical km is
    the ORIGINAL report's km on confirmation, so the broadcast/NHMP alert
    always names the place first reported, not the second sender's km."""
    import time as _time
    existing = find_matching_report(conn, route, type_code, km)
    if existing and existing["sender_phone"] != phone:
        conn.execute(
            "UPDATE reports SET reports_count=reports_count+1, status='red' WHERE id=?",
            (existing["id"],),
        )
        conn.commit()
        # Reply names the km THIS sender reported (Part 2 behaviour, kept);
        # the broadcast/NHMP use the canonical (original) km, returned 4th.
        return (reply_report_saved(route, km, type_code, confirmed=True),
                "report_confirmed", existing["id"], existing["km"])
    if existing and existing["sender_phone"] == phone:
        # Same sender re-reporting the same place: do not inflate the count.
        return (reply_report_saved(route, km, type_code, confirmed=False),
                "report_duplicate", existing["id"], existing["km"])
    cur = conn.execute(
        "INSERT INTO reports (sender_phone, route, km, type, created_epoch, created_at, reports_count, status) "
        "VALUES (?,?,?,?,?,?,1,'yellow')",
        (phone, route, km, type_code, _time.time(), utcnow()),
    )
    conn.commit()
    return reply_report_saved(route, km, type_code, confirmed=False), "report_saved", cur.lastrowid, km

def handle_emergency_flow(conn, phone, body, flow):
    """Advance one step of the EMERGENCY flow. Caller has already checked
    the sender is a registered, active subscriber. Returns (reply, action)."""
    state = flow.get("state", "idle")
    text = (body or "").strip()
    # Restart: EMERGENCY while already in a flow starts again at location.
    if text.upper() == "EMERGENCY":
        set_flow(conn, phone, "awaiting_location")
        reply = reply_location_options()
        log_outbox(conn, phone, reply)
        return reply, "emergency_started"
    if state == "awaiting_location":
        if not text.isdigit() or int(text) not in LOCATION_OPTIONS:
            reply = reply_invalid_choice()
            log_outbox(conn, phone, reply)
            return reply, "invalid_location_choice"
        route = LOCATION_OPTIONS[int(text)]
        set_flow(conn, phone, "awaiting_type", pending_route=route)
        reply = reply_type_options()
        log_outbox(conn, phone, reply)
        return reply, "location_chosen"
    if state == "awaiting_type":
        if not text.isdigit() or int(text) not in TYPE_OPTIONS:
            reply = reply_invalid_choice()
            log_outbox(conn, phone, reply)
            return reply, "invalid_type_choice"
        type_code = TYPE_OPTIONS[int(text)]
        set_flow(conn, phone, "awaiting_km", pending_route=flow.get("pending_route"), pending_type=type_code)
        reply = reply_ask_km()
        log_outbox(conn, phone, reply)
        return reply, "type_chosen"
    if state == "awaiting_km":
        route = flow.get("pending_route")
        type_code = flow.get("pending_type")
        if not text.isdigit():
            reply = reply_invalid_km()
            log_outbox(conn, phone, reply)
            return reply, "invalid_km"
        km = int(text)
        if route is None or type_code is None or km < 0 or km > ROUTE_KM_MAX.get(route, 0):
            reply = reply_invalid_km()
            log_outbox(conn, phone, reply)
            return reply, "invalid_km"
        clear_flow(conn, phone)
        reply, action, rid, canon_km = complete_report(conn, phone, route, km, type_code)
        log_outbox(conn, phone, reply)
        # Part 3: broadcast the alert to the route (not to the sender).
        # On confirmation the alert names the ORIGINAL report's km.
        if action == "report_saved":
            broadcast_alert(conn, route, alert_text(route, km, type_code),
                            exclude_phone=phone, kind="alert", report_id=rid)
        elif action == "report_confirmed":
            broadcast_alert(conn, route, alert_confirmed_text(route, canon_km, type_code),
                            exclude_phone=phone, kind="alert_confirmed", report_id=rid)
            # Confirmed (red) reports are also forwarded to NHMP 130.
            forward_to_nhmp(conn, rid, route, canon_km, type_code)
        # action == "report_duplicate": same sender re-reporting — no broadcast.
        return reply, action
    # idle here should not happen (caller routes EMERGENCY first); be safe.
    reply = reply_unknown()
    log_outbox(conn, phone, reply)
    return reply, "unknown"

def process_sms(conn, from_raw, body_raw):
    """Process one incoming SMS. Returns (reply_text, action).
    Always returns a reply — the gateway always answers."""
    body = (body_raw or "").strip()
    phone = normalize_phone(from_raw)
    tokens = body.upper().split()
    cmd = tokens[0] if tokens else ""

    # Invalid phone: reject everything with the bilingual error.
    # (We still log the attempt in inbox; we cannot reply to a bad number,
    # so the reply is returned to the caller / gateway log, not sent.)
    if phone is None:
        return reply_invalid_phone(), "invalid_phone"

    # Log the incoming message.
    conn.execute(
        "INSERT INTO inbox (from_phone, body, received_at) VALUES (?,?,?)",
        (phone, body, utcnow()),
    )
    conn.commit()

    row = conn.execute(
        "SELECT * FROM subscribers WHERE phone_number = ?", (phone,)
    ).fetchone()
    prune_expired_reports(conn)
    flow = get_flow(conn, phone)

    # ---- HELP -------------------------------------------------------------
    if cmd == "HELP":
        reply = reply_help()
        log_outbox(conn, phone, reply)
        return reply, "help"

    # ---- STOP -------------------------------------------------------------
    if cmd == "STOP":
        clear_flow(conn, phone)
        if row:
            conn.execute(
                "UPDATE subscribers SET status='stopped' WHERE phone_number=?",
                (phone,),
            )
            conn.commit()
        reply = reply_stop()
        log_outbox(conn, phone, reply)
        return reply, "stop"

    # ---- START (re-register with previous route) --------------------------
    if cmd == "START":
        clear_flow(conn, phone)
        if row and row["status"] == "stopped":
            conn.execute(
                "UPDATE subscribers SET status='active' WHERE phone_number=?",
                (phone,),
            )
            conn.commit()
            reply = reply_reg_success(row["route"])
            log_outbox(conn, phone, reply)
            return reply, "start"
        if row and row["status"] == "active":
            reply = reply_already_registered(row["route"])
            log_outbox(conn, phone, reply)
            return reply, "already_registered"
        reply = reply_help()
        log_outbox(conn, phone, reply)
        return reply, "start_no_route"

    # ---- REG --------------------------------------------------------------
    if cmd == "REG":
        clear_flow(conn, phone)
        route = normalize_route(tokens[1]) if len(tokens) > 1 else None
        if route is None:
            reply = reply_invalid_route()
            log_outbox(conn, phone, reply)
            return reply, "invalid_route"
        if row and row["status"] == "active" and row["route"] == route:
            reply = reply_already_registered(route)
            log_outbox(conn, phone, reply)
            return reply, "already_registered"
        if row:
            conn.execute(
                "UPDATE subscribers SET route=?, status='active', "
                "registered_at=? WHERE phone_number=?",
                (route, utcnow(), phone),
            )
        else:
            conn.execute(
                "INSERT INTO subscribers (phone_number, route, registered_at, status) "
                "VALUES (?,?,?, 'active')",
                (phone, route, utcnow()),
            )
        conn.commit()
        reply = reply_reg_success(route)
        log_outbox(conn, phone, reply)
        return reply, "registered"

    # ---- ROUTE ------------------------------------------------------------
    if cmd == "ROUTE":
        clear_flow(conn, phone)
        if not row or row["status"] != "active":
            reply = reply_not_registered()
            log_outbox(conn, phone, reply)
            return reply, "not_registered"
        route = normalize_route(tokens[1]) if len(tokens) > 1 else None
        if route is None:
            reply = reply_invalid_route()
            log_outbox(conn, phone, reply)
            return reply, "invalid_route"
        if row["route"] == route:
            reply = reply_already_registered(route)
            log_outbox(conn, phone, reply)
            return reply, "already_registered"
        conn.execute(
            "UPDATE subscribers SET route=? WHERE phone_number=?", (route, phone)
        )
        conn.commit()
        reply = reply_route_success(route)
        log_outbox(conn, phone, reply)
        return reply, "route_changed"

    # ---- CANCEL (any point in the flow) ------------------------------------
    if cmd == "CANCEL":
        clear_flow(conn, phone)
        reply = reply_cancelled()
        log_outbox(conn, phone, reply)
        return reply, "cancelled"

    # ---- CLEAR (idle only; in a flow it is an invalid choice) ---------------
    if cmd == "CLEAR":
        if flow.get("state") != "idle":
            reply = reply_invalid_choice()
            log_outbox(conn, phone, reply)
            return reply, "invalid_choice_in_flow"
        if not row or row["status"] != "active":
            reply = reply_not_registered()
            log_outbox(conn, phone, reply)
            return reply, "not_registered"
        if len(tokens) < 2 or not tokens[1].isdigit():
            reply = reply_ask_clear_km()
            log_outbox(conn, phone, reply)
            return reply, "clear_needs_km"
        km = int(tokens[1])
        route = row["route"]
        if km < 0 or km > ROUTE_KM_MAX.get(route, 0):
            reply = reply_invalid_km()
            log_outbox(conn, phone, reply)
            return reply, "invalid_km"
        prune_expired_reports(conn)
        cur = conn.execute(
            "UPDATE reports SET status='cleared' "
            "WHERE route=? AND status IN ('yellow','red') AND ABS(km - ?) <= 3",
            (route, km),
        )
        conn.commit()
        count = cur.rowcount
        reply = reply_clear_done(route, km, count) if count else reply_clear_none(route, km)
        log_outbox(conn, phone, reply)
        # Part 3: broadcast the clear update to ALL active subscribers
        # on this route (including the clearer — the spec says "all").
        if count:
            broadcast_alert(conn, route, alert_clear_text(route, km),
                            exclude_phone=None, kind="alert_clear", report_id=None)
        return reply, "road_cleared"

    # ---- EMERGENCY keyword: Part 2 flow -------------------------------------
    if cmd == "EMERGENCY" or flow.get("state") != "idle":
        if not row or row["status"] != "active":
            clear_flow(conn, phone)
            reply = reply_not_registered()
            log_outbox(conn, phone, reply)
            return reply, "not_registered"
        return handle_emergency_flow(conn, phone, body, flow)

    # ---- anything else ----------------------------------------------------
    reply = reply_unknown()
    log_outbox(conn, phone, reply)
    return reply, "unknown"

# ---------------------------------------------------------------- HTTP

HERE = os.path.dirname(os.path.abspath(__file__))

class Handler(BaseHTTPRequestHandler):
    db_path = DB_PATH

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.address_string(), fmt % args))

    def _json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _html(self, text, status=200):
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            index = os.path.join(HERE, "index.html")
            if os.path.exists(index):
                with open(index, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self._html("<h1>Raasta Saathi — Part 1 test page missing</h1>")
            return

        if path == "/health":
            self._json({"ok": True, "system_number": SYSTEM_NUMBER,
                        "mode": GATEWAY_MODE,
                        "gateway_configured": bool(GATEWAY_SEND_URL),
                        "part": "1+2+3-gateway-registration-emergency-flow-broadcast", "db": self.db_path})
            return

        if path == "/subscribers":
            conn = get_db(self.db_path)
            rows = conn.execute(
                "SELECT phone_number, route, registered_at, status "
                "FROM subscribers ORDER BY route, registered_at"
            ).fetchall()
            conn.close()
            subs = [dict(r) for r in rows]
            if qs.get("format", [""])[0] == "html":
                rows_html = "".join(
                    f"<tr><td>{s['phone_number']}</td><td>{s['route']}</td>"
                    f"<td>{s['status']}</td><td>{s['registered_at']}</td></tr>"
                    for s in subs
                ) or "<tr><td colspan=4>No subscribers yet.</td></tr>"
                self._html(
                    "<h1>Subscribers (Part 1)</h1>"
                    "<table border=1 cellpadding=6><tr><th>Phone</th><th>Route</th>"
                    "<th>Status</th><th>Registered</th></tr>" + rows_html + "</table>"
                    "<p><a href='/'>Back to test page</a></p>"
                )
                return
            self._json({"system_number": SYSTEM_NUMBER, "count": len(subs),
                        "subscribers": subs})
            return

        if path == "/reports":
            conn = get_db(self.db_path)
            prune_expired_reports(conn)
            rows = conn.execute(
                "SELECT id, sender_phone, route, km, type, created_at, reports_count, status "
                "FROM reports ORDER BY id DESC LIMIT 200"
            ).fetchall()
            reports = []
            for r in rows:
                d = dict(r)
                # Broadcast status for this report, from the outbox log.
                try:
                    brows = conn.execute(
                        "SELECT to_phone, kind FROM outbox WHERE report_id=? "
                        "AND kind IN ('alert','alert_confirmed') ORDER BY id",
                        (d["id"],),
                    ).fetchall()
                    d["broadcast_recipients"] = len(brows)
                    d["broadcast_to"] = [b["to_phone"] for b in brows]
                    d["broadcast_kinds"] = sorted({b["kind"] for b in brows})
                except sqlite3.OperationalError:
                    d["broadcast_recipients"] = 0
                    d["broadcast_to"] = []
                    d["broadcast_kinds"] = []
                reports.append(d)
            conn.close()
            self._json({"count": len(reports), "reports": reports})
            return

        if path == "/nhmp-forwards":
            conn = get_db(self.db_path)
            rows = conn.execute(
                "SELECT id, report_id, to_phone, route, km, type, body, created_at "
                "FROM nhmp_forwards ORDER BY id DESC LIMIT 200"
            ).fetchall()
            conn.close()
            self._json({"count": len(rows), "nhmp_forwards": [dict(r) for r in rows]})
            return

        if path == "/gateway-status":
            conn = get_db(self.db_path)
            try:
                status = gateway_status_dict(conn)
            finally:
                conn.close()
            self._json(status)
            return

        if path == "/flow":
            phone = normalize_phone(qs.get("phone", [""])[0])
            if phone is None:
                self._json({"ok": False, "error": "invalid phone, use 03xxxxxxxxx"}, status=400)
                return
            conn = get_db(self.db_path)
            flow = get_flow(conn, phone)
            conn.close()
            self._json({"ok": True, "phone": phone, "flow": flow})
            return

        if path == "/outbox":
            conn = get_db(self.db_path)
            # delivery column added in real-gateway mode; old DBs lack it
            # (and very old DBs lack report_id too) -- fall back gracefully.
            try:
                rows = conn.execute(
                    "SELECT id, to_phone, body, created_at, kind, report_id, delivery "
                    "FROM outbox ORDER BY id DESC LIMIT 200"
                ).fetchall()
            except sqlite3.OperationalError:
                try:
                    rows = conn.execute(
                        "SELECT id, to_phone, body, created_at, kind, report_id FROM outbox "
                        "ORDER BY id DESC LIMIT 200"
                    ).fetchall()
                except sqlite3.OperationalError:
                    rows = conn.execute(
                        "SELECT id, to_phone, body, created_at, kind FROM outbox "
                        "ORDER BY id DESC LIMIT 200"
                    ).fetchall()
                rows = [dict(r, delivery="simulated") for r in rows]
            conn.close()
            self._json({"count": len(rows), "outbox": [dict(r) for r in rows]})
            return

        self._json({"ok": False, "error": "not found",
                    "hint": "GET / , /health, /subscribers, /outbox; "
                            "POST /sms/incoming"}, status=404)

    def do_POST(self):
        parsed = urlparse(self.path)
        is_gateway = parsed.path == "/sms/gateway-incoming"
        if parsed.path not in ("/sms/incoming", "/sms/gateway-incoming"):
            self._json({"ok": False, "error": "not found"}, status=404)
            return
        # Optional shared secret for the gateway webhook only.
        if is_gateway and GATEWAY_WEBHOOK_SECRET:
            qs = parse_qs(parsed.query)
            secret = (qs.get("secret", [""])[0]
                      or self.headers.get("X-Gateway-Secret") or "")
            if secret != GATEWAY_WEBHOOK_SECRET:
                self._json({"ok": False, "error": "forbidden: bad gateway secret"},
                           status=403)
                return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        payload = None
        plain_sender = plain_body = None
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            # Plain-text webhook body (e.g. SMS Forwarder template
            # "From: 03001234567 REG M3") -- gateway only, never /sms/incoming.
            if is_gateway:
                plain_sender, plain_body = parse_gateway_plain_text(raw)
                if plain_sender is None or plain_body is None:
                    self._json({"ok": False, "error": "invalid JSON"}, status=400)
                    return
                payload = {}
            else:
                self._json({"ok": False, "error": "invalid JSON"}, status=400)
                return

        if is_gateway:
            if plain_sender is not None:
                from_phone, body = plain_sender, plain_body
            else:
                # sms-gate.app webhook shape + generic shapes (see
                # parse_gateway_webhook): several variants accepted.
                from_phone, body = parse_gateway_webhook(payload)
            if from_phone is None or body is None:
                self._json({"ok": False,
                            "error": "could not parse gateway webhook: "
                                     "need sender + message text",
                            "received": payload}, status=400)
                return
            to_number = SYSTEM_NUMBER
        else:
            from_phone = payload.get("from") or payload.get("from_phone") or ""
            body = payload.get("body") or payload.get("message") or ""
            to_number = payload.get("to") or SYSTEM_NUMBER

        conn = get_db(self.db_path)
        try:
            reply, action = process_sms(conn, from_phone, body)
        finally:
            conn.close()

        if GATEWAY_MODE == "real":
            note = ("REAL mode: this reply was sent through the gateway phone. "
                    "Check GET /gateway-status and /outbox delivery: 'sent' "
                    "means the gateway accepted it, 'failed: ...' means it "
                    "was NOT sent.")
        else:
            note = ("SIMULATED gateway. No real SMS was sent. In real mode "
                    "(GATEWAY_MODE=real) this reply is sent by the gateway "
                    "phone. See REAL_NUMBER_GATEWAY.md.")
        self._json({
            "ok": True,
            "system_number": SYSTEM_NUMBER,
            "mode": GATEWAY_MODE,
            "source": "gateway_webhook" if is_gateway else "simulated_incoming",
            "from": from_phone,
            "to": to_number,
            "received_body": body,
            "action": action,
            "reply": reply,
            "note": note,
        })

def _default_port():
    """Port from the PORT env var (Render/Railway set this), else 7246.
    The --port flag, when given, overrides the env var (argparse default
    is the env value, so an explicit --port still wins)."""
    try:
        return int(os.environ.get("PORT", "7246") or 7246)
    except ValueError:
        return 7246

def main():
    ap = argparse.ArgumentParser(description="Raasta Saathi Parts 1+2+3 — SMS gateway + registration + EMERGENCY flow + Broadcast")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=_default_port())
    ap.add_argument("--db", default=DB_PATH)
    args = ap.parse_args()

    Handler.db_path = args.db
    init_db(args.db)
    print(f"Raasta Saathi — Parts 1+2+3: SMS Gateway + Registration + EMERGENCY flow + Broadcast", flush=True)
    print(f"Gateway mode: {GATEWAY_MODE} | Gateway type: {GATEWAY_TYPE} | System number: {SYSTEM_NUMBER}", flush=True)
    if GATEWAY_MODE == "real":
        print(f"Gateway send URL: {GATEWAY_SEND_URL or '(NOT SET -- set SMS_GATEWAY_SEND_URL)'}", flush=True)
        if GATEWAY_TYPE == "simple":
            print("Simple SMS Gateway mode: sends via POST {\"phone\": ..., \"message\": ...} "
                  "to the Simple SMS Gateway app. That app sends only -- it does NOT "
                  "forward incoming SMS; use a free forwarder or the test page for incoming.", flush=True)
        print("Real SMS will be sent through the gateway phone. "
              "NHMP 130 forwards are logged only (SMS_GATEWAY_SEND_NHMP not set)."
              if not GATEWAY_SEND_NHMP else
              "WARNING: NHMP 130 forwards WILL be sent as real SMS (SMS_GATEWAY_SEND_NHMP=1).", flush=True)
    print(f"Database: {args.db}", flush=True)
    print(f"Test page: http://{args.host}:{args.port}/", flush=True)
    print("Endpoints: POST /sms/incoming | GET /subscribers | GET /outbox | GET /reports | GET /flow | GET /nhmp-forwards | GET /health", flush=True)
    if GATEWAY_MODE == "real":
        print("REAL mode — outgoing SMS go through the gateway phone. "
              "Gateway phone must be on the same Wi-Fi and awake.", flush=True)
    else:
        print("SIMULATED gateway — no real SMS is sent. No internet needed.", flush=True)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)

if __name__ == "__main__":
    main()
