# Raasta Saathi — Presentation Points (SOFTCOM '27, Jugaad 2.0)

**Use this file to make the slides and to record the video. Read it once, then make 10 slides from §2, then record from §3.**

**Deadline:** 5 December 2026, 12:00 PM PKT. **Team:** 3 members — names still missing, fill them in on slide 1 and on Devpost.
**System number in the demo:** 7246 (demo short code, simulated gateway). **Real gateway number:** 03225928278 (Android SIM, Simple SMS Gateway). Do not mix the two numbers up on a slide.

---

## 1. Top 5 strong points — emphasise these, in this order

These are the 5 points that win marks. Say each one on camera, and put each one on a slide.

### 1. The constraint is the product — SMS-only, no internet, no app, no account
> "Google Maps needs internet. The NHMP advisory is checked before the trip, on the web. At the moment a driver needs a warning most, he has no signal. Raasta Saathi needs one bar of SMS signal — not internet, not data, not a smartphone, not an app, not an account."

This is Constraint Fit (25% in Jugaad). It is the strongest score. Lead with it.

### 2. One registration, for life — anyone can both send and receive
> "Send REG M3 once, and you are registered for life. The same person can send an alert and receive one. There is no separate sender signup and receiver signup. To stop, send STOP. To change route, send ROUTE M2."

This is the simplest idea in the project, and judges remember simple ideas.

### 3. Numbers only — a conductor reports, not the driver
> "The sender sends EMERGENCY, then a number for the place, a number for the type, and a KM. Four short texts. No typing sentences, no voice, no reading a long form while driving. The conductor reports. The driver drives."

This answers the safety question before a judge asks it.

### 4. No place = no alert — and one report is only yellow
> "A report with no route or no KM is dropped, not spread. One report is yellow — unconfirmed. A second, different driver at the same place turns it red, and only a red report is forwarded to NHMP 130. We would rather send no warning than a wrong warning."

This is the trust design. It is what makes the system safe to show to judges.

### 5. It is built and tested — 188 tests, stdlib only, no paid API
> "Python standard library only. No Flask, no Twilio, no dependencies, no internet needed to run. 188 automated tests, 0 failed. One SQLite file. That is the whole system."

This is Technical Merit. Say the number "188" on camera. It is a real number, and it is yours.

---

## 2. Slides outline — 10 slides, no more

Make 10 slides. Big text. One idea per slide. Put the exact SMS texts on the slides, word for word, so the judges can read them while you speak.

| # | Slide title | What to put on it (exact text) |
|---|---|---|
| 1 | **Raasta Saathi — One SMS warns a whole route** | Title, team names (fill in), SOFTCOM '27 — Jugaad 2.0, ACM GIKI. Tagline: "No internet. No app. No smartphone. Just SMS." |
| 2 | **The problem** | "M-3, winter, night. Fog comes, visibility goes to almost zero, and a driver has no warning." + "Google Maps needs internet. NHMP advisory is before the trip, on the web." + "Hafizabad M-2 pile-up: 19 dead, over 146 injured — cited as the problem, not as a crash we would have stopped." |
| 3 | **The user** | "A bus conductor and the drivers behind him on M-3, Lahore–Abdul Hakeem, at night in winter. Basic phone, no data, Urdu. A basic 2G phone that can receive SMS is enough." + "Not the user: city drivers with 4G, anyone who wants navigation or ETAs." |
| 4 | **The constraint** | "Works on 1 bar of SMS signal. No internet. No app. No account. No smartphone. Costs almost nothing — one SMS to register." + Lean Machine numbers: "Python stdlib only, 0 dependencies, 1 SQLite file, no paid API." |
| 5 | **How it works — 4 steps** | 1. `REG M3` — register once, for life. 2. `EMERGENCY` — keyword starts the flow. 3. `2` → `2` → `200` — place, type, KM. 4. Alert goes to the route only. Show the 4 SMS texts in full. |
| 6 | **The trust rule** | "1 report = YELLOW, unconfirmed. 2 different senders, same place (±2 km, within 45 min) = RED, confirmed. Only red goes to NHMP 130 — logged only, never sent automatically." + "No place = no alert. Warnings expire after 45 minutes. `CLEAR 200` clears it early." |
| 7 | **Live demo (what you will show)** | Screenshot of the test page + the 3 phones. Label it: "Demo: test page running the same code. Gateway simulated in this demo. Real SMS reply received earlier today — see next slide." |
| 8 | **What is real, what is simulated** | Two columns. Real: "188/188 tests pass. One real SMS reply received through the gateway phone. Broadcast logic, route filtering, NHMP forward — all implemented and tested." Simulated: "The live run uses the test page. 7246 is a demo short code. NHMP 130 is logged only." |
| 9 | **Why not Waze / NHMP / a fog app?** | Prior-art table (short): Waze — needs internet. NHMP advisory — online, before the trip. Fog apps — need internet, sometimes outdated. "What does not exist: a deployed SMS hazard-warning system for Pakistani motorway drivers." |
| 10 | **What is next + thank you** | "First pilot: one fleet on M-3, posters at toll plazas. Then: a real short code / virtual number, Postgres, rate limits, NHMP as a trusted confirmer." + GitHub link + deployed link (fill in) + "Thank you. Raasta Saathi — one SMS warns a whole route." |

**Slide rules:** no slide with more than 6 lines. No invented numbers. No "fully unique". No "stops pile-ups" — always "gives earlier notice". No real phone numbers except the gateway number 03225928278 if you show the real SMS, and the test numbers 03001234567 / 03007654321. Never put a password on a slide.

---

## 3. Demo script — 2-minute live version (use this on stage)

**Cast:** laptop (test page), Phone B (reporter, M-3), Phone C (receiver, M-3), Phone D (M-2, gets nothing). Start with a clean database: stop the server, delete `sms_system.db`, start it again.

| Time | Do this | Say this (exact lines) |
|---|---|---|
| 0:00 | Hold up Phone B. Show Wi-Fi / data OFF. | "No app. No internet. Just SMS. A conductor on M-3 has a basic phone. He texts our number." |
| 0:15 | On the test page, send `REG M3` for 03001234567 and for 03007654321. Show Subscribers. | "One registration, once in a lifetime. Sender and receiver are the same — anyone registered can both send and receive." |
| 0:45 | On the test page, send `EMERGENCY` → `2` → `2` → `200` for 03001234567. Show each reply. | "Four short texts. No app to open, no data, no long form. The conductor reports, not the driver." |
| 1:30 | Show "Phones on route": 03007654321 shows ALERT RECEIVED. Show the Outbox alert text. | "Phone C never typed anything after registering. The alert found it because it is on the same route. A phone on M-2 would get nothing." |
| 1:50 | Close. | "One report is yellow. A second driver at the same place turns it red. A report with no place is dropped, not spread — we would rather send no warning than a wrong warning." |

**Label the demo on camera, in the first 15 seconds:** "This is the test page running the same code as the real system. The gateway is simulated in this demo."

## 4. Demo script — 5–10 minute video version

Follow `VIDEO_SCRIPT.md` minute by minute (6–7 minutes). In short:

- **0:00–0:45 — Problem.** Phones with Wi-Fi/data OFF on a table. Say the M-3 fog lines from §2 slide 2.
- **0:45–1:30 — Register.** `REG M3` for Phone A (M-3), Phone B (M-3), `REG M2` for Phone C (M-2). Show the bilingual replies.
- **1:30–2:15 — Guided.** Send `hello` → "write EMERGENCY" reply. Say: "The system does not guess."
- **2:15–3:45 — EMERGENCY flow.** `EMERGENCY` → `2` → `2` → `200`. Hold each reply on screen for a few seconds. Show one wrong choice (`9`) and the bilingual error, if you have time.
- **3:45–4:45 — Broadcast.** Phone B (M-3) gets the alert. Phone C (M-2) gets nothing — hold it on screen. Phone A (sender) got the confirmation, not the alert.
- **4:45–5:30 — Confirm + NHMP.** Phone B repeats the flow at km 201 → CONFIRMED alert to Phone A, NHMP forward shown in `/nhmp-forwards` (logged only).
- **5:30–6:00 — Honest limits.** Say the safe claim, the simulated gateway, the signal limit, and "earlier notice, not stops pile-ups" — word for word.
- **6:00–6:30 — Close.** The three phones side by side. Closing slide with GitHub + deployed links.

**If something goes wrong while recording:** a wrong number is correct behaviour — show the error and send the correct number. A phone getting no alert is correct if it is on M-2 or stopped — say so. If the server stops, restart it on camera and re-run registration. Do not hide a restart. Do not present the test page as a real SMS.

---

## 5. What to show on screen at each step

| Step | Show on screen |
|---|---|
| Problem | Phones, Wi-Fi/data OFF (show the settings). No stock fog photo unless you label it as stock. |
| Register | The SMS text `REG M3` and the bilingual reply, in full, for 5 seconds each. |
| EMERGENCY flow | Each reply in full: location options 1–6, type options 1–5, "Send KM", "Thank you. Your report is saved: Accident at 200KM on M-3…" |
| Broadcast | Phone B's alert SMS in full: "EMERGENCY: Accident at 200KM on M-3. M-3 par 200KM par accident hai. Slow down. Ahista ho jayein." + Phone C (M-2) with nothing arriving. |
| Confirm | CONFIRMED alert in full + `/nhmp-forwards` on the laptop showing one forward, logged only. |
| Honest limits | One slide, 3 lines: "Gateway simulated in this demo. 7246 is a demo short code. SMS needs signal." |

---

## 6. What NOT to claim (saying any of these will lose marks)

- Do **not** say "fully unique" / "no one ever made this". Say the safe claim: "No deployed SMS hazard-warning system exists for Pakistani motorway drivers."
- Do **not** say "stops pile-ups". Say "gives earlier notice".
- Do **not** say "real SMS" when the SMS was typed on the laptop test page. Say "test page running the same code" and "gateway simulated in this demo".
- Do **not** say a real SMS went to NHMP 130. Confirmed reports are logged only.
- Do **not** say "Bluetooth mesh", "instant phone-to-phone", "Demo Drive", "prerecorded audio", "GPS", or "phone-lock" — none of those are in the SMS system.
- Do **not** say the system number is 7246 in real mode. 7246 is the simulated demo code. The real gateway number is 03225928278.
- Do **not** invent numbers: no user counts, no lives saved, no "X drivers use it". Use only the system's own real numbers: 7246, 188 tests, 45-minute expiry, 5 hazard types, 6 routes, 1 registration for life.

---

## 7. How judges can tell laptop typing from a real phone SMS — and how to demo honestly

**Yes, judges can tell. Here is how:**

1. **The test page is visible.** `http://127.0.0.1:7246/` has a form: "Phone" + "SMS" + "Send SMS to 7246". A real SMS app does not look like that.
2. **No phone screen is shown sending.** In a real demo, the judges see a phone's SMS app sending the message and the reply coming back on the same phone.
3. **The server log gives it away.** `[127.0.0.1] "POST /sms/incoming"` means "this laptop itself". A real gateway forward is `[172.20.10.2] "POST /sms/gateway-incoming"`.
4. **The reply is instant.** A real SMS takes seconds. A test-page reply is instant.
5. **No real SMS appears on a phone.** The alert only appears as "ALERT RECEIVED" on the laptop test page, not as a notification on a phone.
6. **7246 is not a real number.** A judge who tries to text 7246 from their own phone gets nothing.

**How to demo honestly and still stand out:**

- Label the demo in the first 15 seconds: "This is the test page running the same code. The gateway is simulated in this demo."
- Show the one real SMS that **was** received (2026-12-05, through Simple SMS Gateway, via manual relay). Film the phone screen, or show its screenshot, and say: "This real reply was received earlier today through the gateway phone. The live run now uses the test page so you can see every step."
- Show the laptop log and the test page together — Subscribers, Outbox, Reports changing live. That proves the logic is real, even if the last-mile SMS is simulated in this run.
- If a judge asks, answer in one line: "The automatic real-SMS chain worked for sending, and the gateway phone received the SMS, but the automatic forward to the laptop never completed — no POST ever arrived in the server log. So today we show the same code on the test page, and the real reply we did receive is on this phone."
- Never crop out the test page to make laptop typing look like a phone. Judges have seen that before, and it costs more than an honest simulated demo.

---

## 8. Likely judge questions — and the one-line answers

**Q: "What if someone sends a fake report?"**
A: "One report is only yellow — unconfirmed. A second, different driver at the same place turns it red. A report with no place is dropped. Two people could still fake one together — that is why we expire reports after 45 minutes, and why the next step is a registration PIN and rate limits."

**Q: "Why SMS and not an app?"**
A: "Because the driver has no internet at the moment he needs the warning. SMS needs one bar of signal. An app needs data, storage, and a smartphone — he has none of those on that road."

**Q: "Why not just use Waze / Google Maps?"**
A: "Waze needs internet and a modern smartphone. Our driver has a basic phone and no data. And Waze does not warn by SMS in Urdu to a whole route."

**Q: "What if nobody reports? The first driver gets no warning."**
A: "That is true, and we say it. The system only works when drivers warn drivers. That is why the first users must be a fleet on one route, not scattered individuals — so there is always someone ahead to report."

**Q: "What if the gateway phone dies / loses Wi-Fi?"**
A: "Then no real SMS goes out, and the server logs it as failed — it never claims an SMS was sent when it was not. In the long run, the gateway phone is replaced by a cloud SMS number, so there is no phone to die. See the long-run architecture in the README."

**Q: "How does it scale to thousands of drivers?"**
A: "The server is one Python file and one database table per route. The hard part is not the server — it is the SMS cost and the gateway. In production that is a telecom short code or a cloud SMS provider, not a phone. The broadcast logic does not change."

**Q: "How do you make money? Who pays?"**
A: "The driver pays nothing beyond one SMS to register. In the long run, the operator is NHMP / NHA or a transport association — they pay for the gateway number, because they get km-marked hazard reports. We have no partnership yet, and we do not claim one. The first step would be a pilot with one fleet on M-3."

**Q: "Is my phone number safe? You store it in plain text."**
A: "That is a real weakness, and we name it in the report. Today the database is a plain SQLite file on the laptop, and we delete it after the demo. The next step is to hash numbers, rate-limit each number, and move the database to Postgres. The brief says 'it's just a demo' is not an acceptable answer — so we do not use it."

**Q: "Did you really send a real SMS, or was that typed on the laptop?"**
A: "Both, honestly. One real reply was received on a real phone through the gateway phone earlier today. The live run you just saw was typed on the test page, which runs the same code — the gateway is simulated in this demo. The automatic forward from the gateway phone to the laptop never completed, and the server log proves it: no POST ever arrived."

**Q: "What happens when the power cuts?"**
A: "The server is one file and one database. If the laptop loses power, the database is on disk and the flow state survives a restart — that is tested. If the gateway phone loses power, no SMS goes out until it is charged. In production, the server is on Render and the gateway is a cloud number, so a power cut at one place does not stop the other."

**Q: "Why no AI?"**
A: "Because the problem does not need it. A keyword, a number for the place, a number for the type, and a KM — that is the whole report. AI would need internet, cost money, and add nothing a driver can use in fog. The brief penalises AI added for novelty, and we agree with it."
