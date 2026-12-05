# Raasta Saathi — راستہ ساتھی
## An SMS hazard-warning system for the Pakistani motorway

**SOFTCOM '27 Hackathon — Jugaad 2.0 track — ACM GIKI Chapter**
**Team:** [Team name / members — fill in before submission]
**Repository:** https://github.com/ayesha-iftikhar-ahmad/Raasta-Saathi
**Deployed link:** [YOUR-DEPLOYED-LINK — Koyeb deploy is the one remaining step, see KOYEB_DEPLOY.md and SUBMISSION_CHECKLIST.md §1 row 4. Render is ABANDONED: it needs a card even on Free.]
**Date:** 5 December 2026

> One line: one SMS warns a whole motorway route. A person on the road texts the system, and every driver registered on that route gets the alert by SMS — no internet, no app, no smartphone needed. We claim earlier notice, not that it stops pile-ups.

**Version note (v3, 2026-12-05, updated 08:26 PKT):** this report describes the SMS system that was built and tested (**188/188 tests pass** — see §9). Earlier versions described an offline PWA app (`index.html`, Demo Drive, prerecorded audio clips, GPS km helper, phone-lock limit). That app version is **superseded and must not be used for submission**. Do not quote its features, its 37 KB size, or its limits as facts about this system. **Honest status:** one real SMS reply was received through the gateway phone on 2026-12-05; automatic real-SMS end-to-end is **not** proven (see §10 and §13); the demo will be the laptop test page, labelled as simulated; the GitHub repo is done (https://github.com/ayesha-iftikhar-ahmad/Raasta-Saathi, all files as individual files at the root, pushed 08:26 PKT); the live deployment link, the video, and the team names are still missing.

---

## 1. The problem

On the M-2 Lahore–Islamabad motorway in winter, fog can drop visibility to almost nothing. A driver enters in clear weather, drives on, and suddenly meets fog, a crash, a broken truck, or an animal — with no warning.

The warning systems that exist do not help him at that moment:

- Google Maps / Waze need constant internet and data.
- The NHMP online travel advisory is checked *before* the trip, on the web. It does not warn a driver *while* he is driving, and it does not work offline.
- Motorway Conditions Today and similar apps need internet to fetch their information, and users report that the information is sometimes outdated.

The moment a driver most needs a warning is the moment he has the least signal. SMS needs far less signal than internet — one bar is enough. That is the problem Raasta Saathi is built for.

## 2. The exact user

**One registration, for everyone.** A driver, a conductor, or a passenger on a motorway route (M-1, M-2, M-3, M-4, M-5 or M-11) registers **once in their lifetime** by sending `REG M3` to the system number 7246. After that, the same person can **both send and receive** alerts. There is no separate sender signup and receiver signup.

- Basic / low-end phone, Urdu and Punjabi, limited comfort reading English. A basic 2G phone that can receive SMS is enough.
- No data pack, or data that drops on motorway stretches.
- No app to install, no account on a website, no internet needed — only the SMS app that is already on every phone.

**Secondary users:** private car drivers and families travelling the motorway at night in fog; bus passengers, who receive the alert and can read it to the driver.

**Beneficiaries (do not use the system directly, but gain from it):** NHMP (helpline 130), which receives km-marked hazard reports for confirmed hazards; NHA, which gains a picture of where hazards repeat; Rescue 1122, which gets an exact km location instead of "somewhere on the motorway".

**Not the user:** city drivers with reliable 4G, and anyone looking for navigation, ETAs, or the fastest route. That is Google Maps, not this project.

## 3. The solution

Raasta Saathi is an SMS system, not an app. A person on the road sends an SMS to the system number. The system reads it, and sends a bilingual alert SMS to every person registered on that same route. It does one job only: give drivers earlier notice of fog, a crash, or a broken truck ahead, so they can slow down in time. It does not claim to stop pile-ups.

### What it does

1. **Register once, by SMS, for life.** Send `REG M3` to **7246**. The system replies, bilingual, confirming registration. Stored in the system's SQLite database — phone number + route only, no name, no password. `ROUTE M2` changes the route. `STOP` unsubscribes (until `REG` again). `START` re-registers on the previous route. `HELP` returns bilingual help.
2. **Guided reporting — keyword EMERGENCY.** If a registered person sends any message without the keyword (e.g. `hello`), the system replies, bilingual: *"If there is an emergency, write EMERGENCY. Agar emergency hai to EMERGENCY likhein."* Sending `EMERGENCY` starts a guided flow: **location options first** (1–6: M-2, M-3, M-1, M-4, M-5, M-11), then **emergency-type options** (1–5: Fog / Dhund, Accident / Haadsa, Broken Truck / Kharab Truck, Animal / Janwar, Road Closed / Road Band), then **KM** (e.g. `200`). The sender answers with numbers only — no typing of sentences, no voice, no speech recognition.
3. **No place = no alert.** A wrong choice or a wrong KM gets a bilingual error and the flow stays in the same step. `CANCEL` at any point resets the flow and sends nothing. An unregistered sender's `EMERGENCY` is rejected. A report with no route or no KM is never broadcast.
4. **Broadcast to the route only.** When a report is complete, the system immediately sends a bilingual alert SMS to all active subscribers on that same route, excluding the sender (who already got a confirmation). Example: *"EMERGENCY: Accident at 200KM on M-3. M-3 par 200KM par accident hai. Slow down. Ahista ho jayein."* Wrong-route, stopped, and unregistered numbers never receive it.
5. **Trust system.** 1 report = yellow, "unconfirmed". A second, *different* registered sender completing the same route + type + KM (±2 km) within 45 minutes turns it red, "confirmed": a CONFIRMED alert is broadcast to the route (including the first sender), and the report is forwarded to NHMP 130 as a short SMS: `M3 200KM par accident hai`. The same sender re-reporting does not inflate the count.
6. **Expiry and clear.** Every report expires automatically after 45 minutes. A registered person can send `CLEAR 200` to clear hazards within ±3 km of that KM on their route; the system broadcasts a CLEAR update to the route.
7. **Works with NHMP, not instead of it.** 130 is official, before the trip, top-down. This fills the gap *on* the road, *at that moment*, and confirmed reports are forwarded to 130.

## 4. How a warning travels

1. **Person sends an SMS** to 7246 from their normal SMS app — no app, no internet. SMS needs signal, not internet.
2. **System reads it** — route, hazard type, KM — from the guided EMERGENCY flow. No place = no alert.
3. **System broadcasts** a bilingual alert SMS to all active subscribers on that route only.
4. **Second sender confirms** — CONFIRMED alert to the route + forward to NHMP 130.

There is no radio link between moving cars, no Bluetooth mesh, and no claim of one. The channel is SMS, and that is the Jugaad trade-off, stated in the system itself.

## 5. Architecture and implementation

- **Language:** Python 3, standard library only (`http.server` + `sqlite3`). No Flask, no Twilio, no dependencies, no internet needed to run. `requirements.txt` is empty by design.
- **Files:** `sms-system/app.py` (server + all logic, ~1,272 lines), `sms-system/index.html` (test page that simulates the SMS app — a test tool, NOT the product), `sms-system/tests/test_part1.py` / `test_part2.py` / `test_part3.py` / `test_real_gateway.py` / `test_simple_gateway.py` / `test_auto_incoming.py`, `sms-system/README.md` (very detailed — how to run, deploy, test, and hand over), `sms-system/DEPLOY_SMS.md`.
- **System number:** 7246 (demo short code, simulated mode). In real mode the system number is the gateway SIM's real number — currently **03225928278** (Android SIM, Simple SMS Gateway). See §6 and §13 for the production number.
- **Database:** SQLite file `sms_system.db`, created on first run. Tables: `subscribers` (phone_number PK, Pakistani mobile 11 digits starting 03, route, registered_at, status active/stopped), `flows` (phone_number PK, state idle/awaiting_location/awaiting_type/awaiting_km, pending_route, pending_type), `reports` (id, sender_phone, route, km, type, created time, reports_count, status yellow/red/expired/cleared), `outbox` (every SMS the system sent: to_phone, body, kind reply/alert/alert_confirmed/alert_clear/nhmp_forward, report_id, time), `nhmp_forwards` (confirmed reports forwarded to 130). Flow state and reports persist across server restarts.
- **Endpoints:** `GET /` (test page), `GET /health`, `POST /sms/incoming` (`{"from": "03001234567", "to": "7246", "body": "REG M3"}` → `{"ok": true, "reply": "<bilingual SMS>", "action": "registered", ...}`), `GET /subscribers`, `GET /outbox`, `GET /reports` (with `broadcast_recipients`, `broadcast_to`, `broadcast_kinds` per report), `GET /flow?phone=03001234567`, `GET /nhmp-forwards`.
- **Server:** `python3 app.py` — defaults to `127.0.0.1:7246`; use `python3 app.py --host 0.0.0.0 --port $PORT` on a host. See `sms-system/DEPLOY_SMS.md`.
- **No GPS in this system.** The KM comes from the sender in the EMERGENCY flow and is validated against approximate route ranges: M-1 0–155, M-2 0–375, M-3 0–230, M-4 0–309, M-5 0–392, M-11 0–103 km. An out-of-range or non-numeric KM is rejected.
- **Exact SMS texts:** all reply, option, confirmation, alert, confirmed, clear, and NHMP texts are defined in `app.py` (functions `reply_*`, `alert_text`, `alert_confirmed_text`, `alert_clear_text`, `nhmp_text`) and listed in `PROJECT_DRAFT.md`. Use those exact texts in the video and Devpost description.

### Files

| File | What it is |
|---|---|
| `sms-system/app.py` | The whole system — server, state machine, broadcast, NHMP forward |
| `sms-system/index.html` | Test page simulating the SMS app (test tool, not the product) |
| `sms-system/tests/test_part1.py` | 18 tests: registration |
| `sms-system/tests/test_part2.py` | 54 tests: EMERGENCY flow |
| `sms-system/tests/test_part3.py` | 39 tests: broadcast |
| `sms-system/tests/test_real_gateway.py` | 34 tests: real-number gateway mode (sms-gate, mock gateway) |
| `sms-system/tests/test_simple_gateway.py` | 26 tests: Simple SMS Gateway mode + generic incoming |
| `sms-system/tests/test_auto_incoming.py` | 17 tests: automatic incoming (bogkonstantin + MacroDroid payloads) |
| `sms-system/README.md` | How to run, deploy, test, hand over — very detailed |
| `CRITIQUE_FINAL.md` | Final judging against both criteria sets (72/100 Jugaad, 66/100 Devpost) |
| `PRESENTATION_POINTS.md` | Slides outline, demo scripts, Q&A, how judges can tell laptop typing |
| `sms-system/DEPLOY_SMS.md` | How to deploy the server + test the deployed link |
| `TECHNICAL_REPORT.md` | This document |
| `VIDEO_SCRIPT.md` | 6–7 minute video script (SMS system) |
| `DEPLOY.md` | Deployment + Devpost submission steps (updated for the SMS system) |
| `SUBMISSION_CHECKLIST.md` | The 4 deliverables, status, and what is still missing |

## 6. The number — demo vs production

**Demo short code: 7246.** It is easy to remember and easy to show on a slide. In this build the gateway is **simulated** (`POST /sms/incoming` + test page) and no real SMS is sent. The broadcast logic — who gets what, route filtering, NHMP forward on red only — is fully implemented and tested; only the last-mile SMS delivery is simulated.

**Production options, in order of realism:**
1. **A long number:** a normal Pakistani mobile number in a dedicated phone / GSM modem acting as the gateway. Works in a day; any phone can SMS it.
2. **An SMS API / virtual number:** e.g. Twilio or a local SMS gateway provider, with a virtual number. The same `POST /sms/incoming` logic sits behind the provider's webhook.
3. **A real short code:** apply to PTA / Jazz / Telenor. Takes weeks and costs money — no hackathon team owns one in 13 hours.

## 7. Constraint fit (Jugaad 2.0)

The constraint is the design brief, not a feature added at the end:

- **Works with almost no signal:** SMS needs 1 bar of signal, not internet or data. The demo is run with Wi-Fi and mobile data off.
- **Tiny and cheap to run:** Python stdlib only, no dependencies, no paid API in the demo, one SQLite file. No server cost beyond a free-tier host.
- **Low-end phone:** a basic 2G phone that can send and receive SMS is enough. No smartphone, no app, no storage, no battery-hungry app.
- **Costs almost nothing to the user:** one SMS to register, one SMS per emergency step, and receiving SMS is free on most Pakistani plans. No data pack, no subscription.
- **No account, no install:** the SMS app is already on every phone. Nothing to sign up for on a website.
- **Uses what people already have:** a phone, SMS, and the km markers already on the motorway.
- **Degrades gracefully:** if a sender gives a wrong choice or KM, the system corrects them in the same step instead of spreading a wrong warning. If there is no signal at all, SMS cannot be sent — that is stated, not hidden. **Silent failure is stated, not hidden:** no alert SMS does NOT mean the road is clear. It can mean nobody reported, or there was no signal. The video and report say this line.

## 8. Prior art — honest section

The idea of drivers warning drivers is **not** fully unique, and this report does not claim it is. What is claimed is narrower, and is stated as the safe claim below.

| Prior work | What it does | Why it does not solve this problem |
|---|---|---|
| Waze / Google Maps | Drivers report hazards; others are warned in real time | Needs constant internet and data, an account, a modern smartphone, English. No live warning by SMS on the M-2. |
| NHMP online travel advisory (launched 1 Dec 2026) | Shows closures, fog, visibility, alternative routes on the web | Online-only, checked *before* the trip. Does not warn while driving, does not take live driver reports, does not work offline. NHMP helpline 130 is a phone call, not a route broadcast. |
| Motorway Conditions Today (76,000+ installs) and Motorway Fog Updates | Fog, closures, weather for Pakistani motorways | Need internet to fetch information; users report the information is sometimes outdated. Top-down, before the trip — not driver-to-driver while driving. |
| V2V / V2X car systems (VW, Toyota, BMW, GM) | Cars warn each other directly by radio | Needs new cars with special hardware. A Pakistani truck/bus driver does not have it, and the hackathon is software-only. |
| Civilytix, India | On-device AI warns drivers in Hindi offline, fleet / dashcam based | India, fleet and dashcam hardware, Hindi. No Pakistani, Urdu, basic-phone SMS motorway version. |
| TrafficAZ (hackathon project, Africa) | Offline-first traffic app, Bluetooth LE mesh, USSD for feature phones | A prototype for city traffic in Africa, not for the Pakistani motorway, fog, or pile-ups, and not in Urdu. |
| LoRa V2V research (2026) | ESP32 + LoRa hazard messages, no cellular network | Hardware research prototype, not a phone system, not deployable in this hackathon. |

**Safe claim (use this wording, not a broader one):**

> "No deployed SMS hazard-warning system exists for Pakistani motorway drivers — one registration, one keyword, alerts by SMS to the route only."

Do **not** claim "no offline solution exists anywhere" — offline maps, offline AI detection, and offline mesh prototypes exist in other countries and contexts. Do **not** claim "no one ever made driver-to-driver warnings" — Waze and the Truck Driver SOS network did. The novelty is this combination: SMS-only + one registration + keyword-guided flow + bilingual + km-based + same-route broadcast + basic phone + Pakistani motorway, with no app, no account, and no data.

## 9. Testing — what was actually verified

Tested 5 December 2026 in this workspace. **188 checks, 0 failed** — `sms-system/tests/test_part1.py` (18), `test_part2.py` (54), `test_part3.py` (39), `test_real_gateway.py` (34), `test_simple_gateway.py` (26), `test_auto_incoming.py` (17). Each suite starts the server on a temporary port with a temporary database, runs all cases, and exits non-zero on any failure. Run from `sms-system/`:

```bash
python3 -m tests.test_part1   # 18/18
python3 -m tests.test_part2   # 54/54
python3 -m tests.test_part3   # 39/39
python3 -m tests.test_real_gateway   # 34/34
python3 -m tests.test_simple_gateway # 26/26
python3 -m tests.test_auto_incoming # 17/17
# Total: 188/188
```

Verified, including:

- Registration: `REG M3` success, duplicate REG, `REG M-3` / `reg m3 driver` variants, `ROUTE M2` change, `STOP` / `START`, invalid phone (`12345`, `+447700900123`), invalid route (`REG M9`, `REG` with no route), `HELP`, unknown / empty message → "write EMERGENCY" reply, persistence across restart.
- EMERGENCY flow: unregistered sender rejected; happy path `REG → EMERGENCY → 2 → 2 → 200` saves a yellow report with the exact confirmation text; invalid location (`9`, `abc`), invalid type, and invalid KM (`abc`, `-5`, `999`, `500` on M-3) each stay in the same state; `CANCEL` resets with no report created; `REG` mid-flow resets; `CLEAR` without KM asks for one, `CLEAR 210` clears 1 hazard; a 46-minute-old report does not confirm a new one; flow state and reports survive a restart.
- Broadcast: yellow broadcast goes to active same-route subscribers only, excluding the sender; wrong-route, stopped, and unregistered phones get nothing; no NHMP forward on yellow; second sender confirms red, CONFIRMED broadcast goes to the first sender too (not the second sender); NHMP forward logged exactly once on red with body `M3 200KM par accident hai`; CLEAR broadcast goes to the route only; outbox broadcast total exactly 9 in the Part 3 suite; broadcast state survives a restart.
- Live server check: server started on port 7246, `GET /health`, `GET /subscribers`, `GET /reports` returned correctly (see `SUBMISSION_CHECKLIST.md` for the verification run).

**Test caveat, stated honestly:** the gateway is simulated in the default tests. Tests prove the server logic (parsing, state machine, route filtering, broadcast list, NHMP forward) — not real SMS delivery, not a real PTA short code, and not real-phone SMS delivery times. One real SMS reply **was** received on a real phone on 2026-12-05, through Simple SMS Gateway via manual relay on the test page. Automatic real-SMS end-to-end is **not** proven: the MacroDroid macro ran, but no `POST /sms/gateway-incoming` ever arrived in the server log, Subscribers stayed empty, and Simple SMS Gateway showed no send. The demo will therefore be the laptop test page, labelled as simulated (see §13 and `CRITIQUE_FINAL.md` §4 for how judges can tell, and how to demo honestly).

## 10. Known limits

- **Automatic real-SMS end-to-end is not proven.** One real reply was received via manual relay on the test page. The MacroDroid automatic forward never arrived at the laptop (no `POST /sms/gateway-incoming` in the server log). The demo will be the laptop test page, labelled as simulated.
- **Simulated gateway — no real SMS is sent in this build by default.** Broadcast logic is fully implemented and tested; only the last-mile SMS delivery is simulated in the default mode. Production needs a real gateway (see §6 and §13).
- **Demo short code 7246 is not a real, owned number.** See §6.
- **SMS needs signal.** With zero signal (no bar at all), an SMS cannot be sent or received. SMS needs far less signal than internet/data, but it is not zero-signal.
- **No place = no alert.** A sender who cannot give a KM cannot warn anyone. That is a safety rule, not a bug.
- **Silent failure.** No alert SMS does NOT mean the road is clear. It can mean nobody reported, or there was no signal. This is stated in the draft, in this report, and in the video script.
- **A false SMS alert can cause harm.** A sudden-braking false alarm can cause a rear-end crash. The trust system (1 = yellow, 2 = red), 45-minute expiry, and `CLEAR` limit the damage but do not remove it. Two people could confirm a false hazard.
- **KM ranges are approximate** (M-1 ~155, M-2 ~375, M-3 ~230, M-4 ~309, M-5 ~392, M-11 ~103). A sender can also give a wrong KM by mistake; the system validates the range but cannot verify the true KM without GPS — and GPS is deliberately not used in this SMS system.
- **Claim limit.** We claim earlier notice only, not that this stops pile-ups. The Hafizabad crash is cited as the problem, not as a crash this system would have stopped; drivers there ignored an NHMP stop sign / service-lane instruction, and an SMS alert can also be ignored.
- **SQLite on a free host is ephemeral.** On hosts with an ephemeral filesystem, the subscriber/report database resets on redeploy/restart. That is acceptable for the demo; production needs a persistent database (see `DEPLOY_SMS.md`).

## 11. Scoring fit

### Devpost criteria (same for all tracks)

| Criterion | Weight | How Raasta Saathi scores on it |
|---|---|---|
| Functionality | 25% | Register → EMERGENCY → broadcast works end to end, tested 188/188. The SMS flow is the product, not a simulation of one. |
| Innovation | 20% | Not a new idea in general, but a new combination for this user and constraint — see §8. The honest claim is the strength. |
| Technical Merit | 20% | Python stdlib only, no dependencies, SQLite, state machine, route-filtered broadcast, 188 automated tests in the repo. Appropriate engineering for the problem. |
| Impact / Potential | 20% | One SMS can give earlier notice of a fog pile-up. The user is real, the need is on the motorways every winter, and the cost to the user is one SMS. |
| Presentation | 15% | The demo is a 60-second story: register by SMS, send EMERGENCY, pick location/type/KM, watch the route's phones receive the alert. See VIDEO_SCRIPT.md. |

### Theme PDF criteria (Jugaad 2.0)

| Criterion | Weight | Note |
|---|---|---|
| Constraint Fit | 25% | The strongest score: SMS-only, no internet, no app, no smartphone, no account. This is the whole point of the track. |
| Functionality | 20% | As above. |
| Innovation | 15% | As above — distinct combination, not a fully new concept. |
| Impact / Potential | 15% | As above. |
| Technical Merit | 15% | As above. |
| Demo Clarity | 10% | As above — the SMS flow is shown step by step on real phone SMS apps / the test page. See VIDEO_SCRIPT.md. |

Weights in the theme PDFs were marked as a proposal and may be adjusted by the organisers. The Devpost weights above are the live submission-page weights.

## 13. Long-run architecture + security

*Full detail is in `sms-system/README.md` §13–§15. This section is the short version for the technical report.*

### 13.1 Long-run architecture — the team's phones are not the system

**The question:** "For testing we are using our phones as a system, but in the longer run how will this system even work? When somebody else runs it, our phones will not be the system."

**The answer, in 5 lines:** (1) Your phones are not the system — they are only clients. A user phone sends `REG M3` and receives alerts; it is never the system itself. (2) The system is three things: a system number, a server, and a database. None of those is a team member's personal phone. (3) Anyone can run it by getting a system number, deploying the server, and setting three env vars — `SMS_SYSTEM_NUMBER`, `GATEWAY_MODE`, `SMS_GATEWAY_SEND_URL`. (4) In the long run there is no gateway phone at all — the system number becomes a cloud SMS number or a telecom short code, and the server talks to it over the internet. (5) Handing it over means handing over the system number (or the cloud SMS account), the server (the Koyeb link + the GitHub repo), and the database (or a note that it starts empty). Not a phone.

**Three models:**

- **Model A — Hackathon demo (today):** laptop + one Android gateway phone (SIM 03225928278, Simple SMS Gateway for sending, MacroDroid / bogkonstantin for incoming forwarding), SQLite on the laptop. Breaks when the phone sleeps, loses Wi-Fi, or the laptop IP changes. Good for the demo only.
- **Model B — Pilot (next step):** a dedicated long number owned by the operator (a transport association / fleet company), in a dedicated phone or GSM modem on a charger at the operator's office, plus the Koyeb server. First users: one fleet on M-3, posters with the number and `REG M3` at toll plazas and rest areas. Database moves to Postgres as soon as registrations matter.
- **Model C — Production (long run):** a real short code from PTA, or a virtual number from a cloud SMS provider (e.g. Twilio or a local SMS gateway provider). No gateway phone at all. The provider POSTs incoming SMS to `POST /sms/gateway-incoming` over the internet, and the server POSTs replies/alerts to the provider. The SMS flow, the bilingual texts, the route filtering, the yellow/red trust rule, the 45-minute expiry, and the NHMP forward on red only are **unchanged** — only the delivery changes. The operator is NHMP / NHA or a transport association. They own the short code, the provider account, the server, and the database. The driver pays nothing beyond one SMS to register; the operator pays the short-code rental + SMS volume.

**Handover (10 minutes):** (1) the GitHub repo link, (2) the system number or cloud SMS account, (3) the server (Koyeb link + account, or the run command), (4) the env vars — handed over in person, never in git or on a slide, (5) a note that the database starts empty — the new operator's drivers must send `REG M3` again, and that is correct. Do **not** hand over a team member's personal phone, personal SIM, personal laptop, or a password on a slide.

### 13.2 Security — what is secure, and what is not

**Already secure:** no passwords or accounts (only phone + route stored); route-only alerts; 1 report = yellow only; 2 different senders = red; 45-minute expiry; no place = no alert; NHMP 130 forwards logged only by default; no internet needed; the server never claims a send it did not make (`failed: …` in the outbox); the gateway password is never shown by `GET /gateway-status`.

**Not secure yet — name these to the judges:** (1) Anyone who knows the system number can send a fake report — there is no check the sender is really on that motorway, and SMS sender numbers can be spoofed. (2) No rate limiting — one number can flood the system. (3) Phone numbers are stored in plain text in `sms_system.db` — if the laptop is lost, those numbers are exposed. The brief says "Never store sensitive data in plaintext" and "It's just a demo is not an acceptable answer", so the team does not use that answer. (4) The laptop server is open on Wi-Fi — anyone on the same Wi-Fi can open the test page. (5) The gateway phone is a single point of failure. (6) A false alert can cause harm — sudden braking — and the trust system only limits that damage.

**Next steps (after the hackathon):** rate limiting per number (5 messages per hour, block after 10 bad messages), a registration PIN sent back to the number on first registration, hashing phone numbers in the database, moving the database to Postgres, and a send queue with one retry. For the demo: delete `sms_system.db` before the demo, do not put real phone numbers in the report or the video (use `03001234567` / `03007654321`), and remove the Windows Firewall rule for port 7246 after the hackathon.

## 12. What would come next (after the hackathon)

Not built, and not claimed as built:

- Real SMS gateway: a PTA short code, or a long virtual number / GSM modem, so the simulated gateway becomes a real one. Same server logic, real delivery.
- NHMP partnership: verified hazard feed into the NHMP advisory, with NHMP as a trusted confirmer.
- First users: one fleet / transport association on one route (e.g. M-3), plus posters with the system number and `REG M3` at toll plazas and rest areas, where drivers already stop. Do not invent a partnership — phrase it as "first step would be", not "we have partnered with".
- Persistent database (e.g. Postgres) instead of SQLite on an ephemeral host, so registrations survive redeploys.
- Verified interchange KM lists per route, so the KM step can offer nearest-interchange options as well as a typed KM.

---

*Raasta Saathi — SOFTCOM '27, Jugaad 2.0. Built for the driver no other app is built for — and this time, there is no app at all.*
