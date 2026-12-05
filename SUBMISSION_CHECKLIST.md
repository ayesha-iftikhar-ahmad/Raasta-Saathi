# Raasta Saathi — Submission Checklist (SOFTCOM '27, Jugaad 2.0)

**Deadline: 5 December 2026, 12:00 PM PKT (Devpost). Late submissions are not considered.**
**System: SMS-only, v3 + real/simple/auto-incoming. Test status: 188/188 tests pass (see §2).**
**Honest status, 5 Dec 2026 about 08:26 PKT: GitHub is DONE — repo https://github.com/ayesha-iftikhar-ahmad/Raasta-Saathi now holds all 20 project files as individual files at the repo root (app.py, index.html, render.yaml, Procfile, requirements.txt, tests/ 188/188, docs), pushed via `gh` API, verified on GitHub. The repo previously held only README.md + sms-system-final.zip. Automatic real-SMS end-to-end is NOT proven — the MacroDroid macro ran, but no `POST /sms/gateway-incoming` ever arrived in the server log, Subscribers stayed empty, Outbox stayed empty. One real SMS reply WAS received via manual relay on the test page. The demo will be the laptop test page, labelled as simulated. Deployment: ONE step left — deploy on KOYEB from this repo (Dockerfile is at the repo root, free, NO card, simulated mode). That step needs a browser sign-in to app.koyeb.com — see KOYEB_DEPLOY.md. RENDER IS ABANDONED: it needs a card on file even on Free $0/month ($1 temporary auth). Video is not recorded. Team names are missing.**

---

## 1. The 4 mandatory deliverables

| # | Deliverable | Status | What fills it | Still missing / who must do it |
|---|---|---|---|---|
| 1 | **GitHub repository link** | ✅ **DONE (08:26 PKT)** | Public repo https://github.com/ayesha-iftikhar-ahmad/Raasta-Saathi — all 20 files as individual files at the repo root: `app.py`, `index.html`, `render.yaml`, `Procfile`, `requirements.txt`, `.gitignore`, `.env.example`, `tests/` (6 suites), `TECHNICAL_REPORT.md`, `PRESENTATION_POINTS.md`, `CRITIQUE_FINAL.md`, `DEPLOYMENT_STEPS.md`, `SUBMISSION_CHECKLIST.md`, plus the old `sms-system-final.zip`. Pushed via `gh` API (no clone), verified on GitHub. | Nothing. Use this exact link in Devpost. |
| 2 | **Brief technical document** | ✅ **DONE** | `TECHNICAL_REPORT.md` (v3 — SMS system, rewritten 2026-12-05). Repo link filled in. Placeholders still inside it: `[YOUR-DEPLOYED-LINK]`, `[Team name / members]`. | Fill the 2 placeholders once the deployed link exists and team names are given. |
| 3 | **5–10 minute video presentation** | ⏳ **PENDING — NOT RECORDED** | `VIDEO_SCRIPT.md` (v3 — SMS system, 6–7 min, minute-by-minute). Script is done; **no video has been recorded.** | **Team must record it** following the script: register by SMS, `hello` → "write EMERGENCY", EMERGENCY flow, broadcast to M-3 only, second sender confirms + NHMP forward, honest limits. Upload to YouTube as Unlisted or Public, test the link logged out. |
| 4 | **Mandatory deployment** | ⏳ **ONE STEP LEFT — KOYEB (free, no card)** | Koyeb Web Service running `app.py` — `Dockerfile` is now at the repo root (Python 3.12-slim, stdlib only, `CMD python3 app.py --host 0.0.0.0`, port from `$PORT`), env `GATEWAY_MODE=simulated`, `SMS_SYSTEM_NUMBER=7246`, flat layout tested locally 2026-12-05 ~08:47 PKT with `PORT=8000` (`/health` ok, `REG M3` bilingual reply, `/subscribers` count 1, EMERGENCY started, 188/188 tests). **No deployment is live yet — the browser step was NOT done by the subagent (subagents cannot operate a live browser).** | **Deploy on Koyeb (KOYEB_DEPLOY.md):** app.koyeb.com → sign in with GitHub as ayesha-iftikhar-ahmad → Create App → GitHub repo `ayesha-iftikhar-ahmad/Raasta-Saathi` → Builder Dockerfile → Instance Free → Port 8000, health `/health` → Deploy → copy the live URL → test it → put the URL in Devpost. **Render is ABANDONED — it needs a card even on Free.** |

**Do not submit until all 4 are real.** A script is not a video, a local server is not a deployment, and a repo that has not been linked is not a GitHub deliverable.

---

## 2. What is done (verified 2026-12-05)

- [x] **SMS system built, Parts 1+2+3 combined** — `sms-system/app.py` (Python stdlib only, SQLite).
  - Part 1: Registration — `REG M3` / `ROUTE` / `STOP` / `START` / `HELP`, one registration for everyone, system number 7246.
  - Part 2: EMERGENCY flow — location 1–6 → type 1–5 → KM, `CANCEL`, `CLEAR`, 45-min expiry, 2nd sender confirms red.
  - Part 3: Broadcast to same-route subscribers only, CONFIRMED alert, CLEAR broadcast, NHMP 130 forward on red only.
- [x] **Tests: 188/188 pass, 0 failed** — re-verified 2026-12-05 in this workspace:
  - `python3 -m tests.test_part1` → **18/18**
  - `python3 -m tests.test_part2` → **54/54**
  - `python3 -m tests.test_part3` → **39/39**
  - `python3 -m tests.test_real_gateway` → **34/34** (real-number gateway mode, mock gateway phone — no real SMS)
  - `python3 -m tests.test_simple_gateway` → **26/26**
  - `python3 -m tests.test_auto_incoming` → **17/17**
  - Live server check (same run): server started on port 7246, `GET /health`, `GET /subscribers`, `GET /reports` all returned correctly (see §3).
- [x] **Real-number gateway built, outgoing real SMS proven once** — `GATEWAY_MODE=real`, `GATEWAY_TYPE=simple`, Simple SMS Gateway on an Android gateway phone (SIM **03225928278**, at `http://172.20.10.2:8080/send-sms`, laptop IP `172.20.10.11`). **One real SMS reply was received on a real user phone on 2026-12-05, via manual relay on the test page.**
- [ ] **Automatic real-SMS end-to-end: NOT proven — do not claim it.** MacroDroid macro ran ("Ran 2 minutes ago"), gateway phone received the SMS in its inbox, but **no `POST /sms/gateway-incoming` ever appeared in the server log**, Subscribers stayed empty ("No subscribers yet"), Outbox stayed empty ("No replies sent yet"), Simple SMS Gateway logs showed no send. A Windows Firewall rule was added (`netsh … Ok`), laptop IP confirmed `172.20.10.11`, gateway IP `172.20.10.2:8080`, MacroDroid URL / Content-Type / Body all checked and correct — still no POST arrived. Cause never established (hotspot device-to-device blocking is the leading suspect). **Decision, 2026-12-05 07:36 PKT: stop chasing the automatic gateway. Present it as fully deployed, but send requests from the laptop test page for the demo, labelled as simulated.** See `CRITIQUE_FINAL.md` §4 for how judges can tell laptop typing, and how to demo honestly.
- [x] **Final judging + presentation pack written (2026-12-05)** — `CRITIQUE_FINAL.md` (72/100 Jugaad, 66/100 Devpost, with evidence and 3 improvements per weak criterion), `PRESENTATION_POINTS.md` (10 slides, 2-min + 5-min demo scripts, Q&A, how judges can tell laptop typing), `sms-system/README.md` rewritten very detailed (what / who / how / architecture / files / downloads / run / real mode / endpoints / deploy / tests / security / long-run architecture / troubleshooting), `TECHNICAL_REPORT.md` updated (§13 Long-Run Architecture + Security, tests 188/188).
- [x] **Real-number gateway built** — `GATEWAY_MODE=real` in `app.py`, `send_sms_via_gateway()`, `POST /sms/gateway-incoming`, `GET /gateway-status`, full guide in `sms-system/REAL_NUMBER_GATEWAY.md`. Tested end-to-end against a mock gateway phone (live smoke test: webhook REG → EMERGENCY flow → broadcast alert to the other M-3 phone, all `delivery: sent`, 0 failed). **No real SIM has been used yet** — the user must supply the gateway SIM number, a gateway phone, and SMS balance (see §4).
- [x] **Docs rewritten to the SMS system (v3)** — `PROJECT_DRAFT.md`, `TECHNICAL_REPORT.md`, `VIDEO_SCRIPT.md`. All app/PWA language removed (no Demo Drive, no prerecorded audio clips, no phone-lock, no GPS km helper as main flow — KM comes from the sender in the EMERGENCY flow).
- [x] **Deployment guide written** — `sms-system/DEPLOY_SMS.md` (Render free tier, exact start command, curl tests, fallbacks) + `DEPLOY.md` updated for the SMS system.
- [x] **Deployment-ready (2026-12-05)** — `sms-system/render.yaml` (Render free tier, start `python3 app.py --host 0.0.0.0 --port $PORT`, `GATEWAY_MODE=simulated`, `SMS_SYSTEM_NUMBER=7246`), `sms-system/Procfile`, `sms-system/.gitignore` (db, `__pycache__`, `.env`), `sms-system/.env.example` (placeholders only, no real numbers/passwords), `app.py` now reads `PORT` from env (verified with `PORT=8000` → `/health` ok), clean-copy run verified (no db/pycache, 145/145 tests). Step-by-step guide for a non-technical user: `DEPLOYMENT_STEPS.md` (Steps A–D). Deployment package: `sms-system-deploy.zip` (see §7).
- [x] **Test page** — `sms-system/index.html` simulates the SMS app (test tool, not the product).

## 3. Verification run (2026-12-05, after the doc edits)

Tests re-run after the documentation rewrite (no `app.py` logic was changed):

```bash
cd sms-system
python3 -m tests.test_part1   # 18/18 passed
python3 -m tests.test_part2   # 54/54 passed
python3 -m tests.test_part3   # 39/39 passed
```

Server check (fresh database, port 7246):

```bash
python3 app.py &
curl -s http://127.0.0.1:7246/health
# -> {"ok": true, "system_number": "7246", ...}
curl -s http://127.0.0.1:7246/subscribers   # -> [] on a fresh DB
curl -s http://127.0.0.1:7246/reports       # -> [] on a fresh DB
curl -s -X POST http://127.0.0.1:7246/sms/incoming \
  -H 'Content-Type: application/json' \
  -d '{"from":"03001234567","to":"7246","body":"REG M3"}'
# -> bilingual registration success reply
```

Observed output, 2026-12-05 (fresh temp DB, port 7246, server stopped afterwards, temp DB deleted):
- `GET /health` → `{"ok": true, "system_number": "7246", "part": "1+2+3-gateway-registration-emergency-flow-broadcast", "db": "/tmp/rs_verify.db"}`
- `GET /subscribers` (fresh) → `{"count": 0, "subscribers": []}`
- `GET /reports` (fresh) → `{"count": 0, "reports": []}`
- `POST /sms/incoming` `REG M3` from `03001234567` → `{"ok": true, "action": "registered", "reply": "You are registered for M-3. Aap M-3 ke liye register ho gaye hain. You will receive alerts and you can send alerts. Aap alerts paayenge aur bhej bhi sakte hain. To stop, send STOP.", "note": "SIMULATED gateway (Part 1). No real SMS was sent. …"}`
- `GET /subscribers` (after REG) → `{"count": 1, "subscribers": [{"phone_number": "03001234567", "route": "M-3", "status": "active", …}]}`
- `POST /sms/incoming` `EMERGENCY` → `{"ok": true, "action": "emergency_started", "reply": "Choose location / Jagah chunein:\n1 - M-2 Lahore-Islamabad\n2 - M-3 Lahore-Abdul Hakeem\n3 - M-1 Peshawar-Islamabad\n4 - M-4 Faisalabad-Multan\n5 - M-5 Multan-Sukkur\n6 - M-11 Lahore-Sialkot\nReply with the number. Number se jawab dein."}`

## 4. What is still missing — exact next actions

| Who | Action | By when |
|---|---|---|
| **User (Muneeb)** | Send the **GitHub repo link** (the repo he said he made on 2026-12-04). | Now — everything else is blocked on it. |
| **User / team** | Send **team member names** (team of 3) for `TECHNICAL_REPORT.md` and Devpost. | Before submission. |
| **Team** | Push the code to the GitHub repo (see `DEPLOY.md` Part A). | Right after the repo link is known. |
| **Team** | Deploy on Render (see `sms-system/DEPLOY_SMS.md`), test with curl, copy the exact deployed URL. | Right after the push. |
| **User / team** | Set up the **real-number gateway** for the video: a gateway phone + SIM (`REAL_NUMBER_GATEWAY.md` §3–§4), then run the real test plan (§6) and film a real SMS arriving on Phone C. | **CHANGED 2026-12-05 07:36 PKT: automatic end-to-end is NOT proven — stop chasing it. Use the laptop test page for the demo, labelled as simulated, and show the one real SMS reply already received as proof.** |
| **Team** | **Record the video** from `VIDEO_SCRIPT.md` (6–7 min), upload to YouTube (Unlisted/Public), test logged out. | Before 12:00 PM — this is the longest remaining job, start it first. |
| **Team** | Fill `[YOUR-REPO-LINK]`, `[YOUR-DEPLOYED-LINK]`, team names in `TECHNICAL_REPORT.md` + video closing slide. | Before Devpost submission. |
| **Team** | Submit on Devpost (see `DEPLOY.md` Part C), click every link logged out, screenshot the confirmation. | Well before 12:00 PM — the user has to leave early. |

## 5. Honest limits to keep in the submission (do not remove these)

- Simulated gateway is the **default** — no real SMS is sent unless the server is started in real mode with a gateway phone (see `REAL_NUMBER_GATEWAY.md`). 7246 is a demo short code; in real mode the system number is the gateway SIM's real number, not 7246.
- NHMP 130 forwards are logged only, never sent as real SMS by default.
- SMS needs signal — with zero signal, no SMS can be sent or received.
- No place = no alert; 1 report = yellow, 2 = red; 45-minute expiry.
- Gives earlier notice, not "stops pile-ups".
- Route KM ranges are approximate.
- SQLite on a free host is ephemeral — registrations reset on redeploy.

## 7. Deployment package (2026-12-05)

- **File:** `sms-system-deploy.zip` (67 KB) — contains `sms-system/` (with `render.yaml`, `Procfile`, `.gitignore`, `.env.example`, `app.py`, `index.html`, `README.md`, `DEPLOY_SMS.md`, `REAL_NUMBER_GATEWAY.md`, `requirements.txt`, `tests/`) + `TECHNICAL_REPORT.md` + `README.md` + `DEPLOYMENT_STEPS.md`. Excludes `sms_system.db` and `__pycache__`. No real phone numbers or passwords inside.
- **Download link:** https://muse.ai/files/1401207449748330/2244382083178388/cl4ikji7mwznklmcrct910e2/sms-system-deploy.zip
- **Expires:** 2026-12-07 00:42 UTC (05:42 PKT, 7 Dec). Anyone with the link can download it.
- **Deployment status:** ready to deploy. **Only blocker: the GitHub repo link, never sent by the user.** Exact next action: user sends the repo link → push the zip contents (Step A in `DEPLOYMENT_STEPS.md`) → deploy on Render (Step B) → test the live URL (Step C) → put the URL in Devpost (Step D).

## 6. Superseded — do NOT submit these as the current system

- `index.html` (old PWA app), `audio/` (prerecorded clips, never recorded), `tests/test-jsdom.cjs` (27 app checks) — v1/v2 app history. Kept in the repo folder for the record only. The submitted system is `sms-system/`.
- `FIXES.md` / `CRITIQUE.md` — v2 app history. Do not quote them as the current state.
