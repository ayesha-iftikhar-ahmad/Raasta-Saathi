# Raasta Saathi — Deploy on Koyeb (FREE, no card, no premium)

**Render is abandoned.** Render requires a card on file even on its Free
$0/month plan ($1 temporary authorisation). Do NOT go back to Render.
Koyeb's free tier is genuinely free: 1 web service, 0.1 vCPU, 512 MB RAM,
always-on (no sleep), **no credit card required**, sign in with GitHub.
Live URL looks like `https://<app-name>-<user>.koyeb.app`.

## What is already ready in this repo
- `Dockerfile` at the repo root — Python 3.12-slim, stdlib only, no
  dependencies. `CMD ["python3", "app.py", "--host", "0.0.0.0"]` — the
  port comes from Koyeb's `$PORT` env var, which `app.py` already reads.
- `app.py`, `index.html`, `requirements.txt` (stdlib only, empty on
  purpose), `Procfile` — all at the repo root.
- Tested locally 2026-12-05 ~08:47 PKT with `PORT=8000`: `/health` ok,
  `/` 200, `REG M3` bilingual reply, `/subscribers` count 1, EMERGENCY
  started, **188/188 tests pass** on that layout.

## Exact steps (browser, ~10 minutes)
1. Go to https://app.koyeb.com — sign in **with GitHub** as
   `ayesha-iftikhar-ahmad` (the same account that owns this repo).
   No password, no new account, no card. If Koyeb asks Ayesha to
   approve on her phone, she taps Yes / the number shown.
2. Click **Create App** (or **Create Service → Web Service**).
3. Source: **GitHub** → connect / pick repo
   `ayesha-iftikhar-ahmad/Raasta-Saathi`, branch `main`.
4. Builder: **Dockerfile** (auto-detected from the repo root).
   If it offers Buildpack instead, Dockerfile is still the right pick.
5. Instance: **Free** (0.1 vCPU, 512 MB RAM). Region: pick the
   closest to Pakistan — Frankfurt (EU) is usually the closest free
   region Koyeb offers; Washington (US) also works. There is no
   Pakistan region on Koyeb either.
6. Port: **8000** (the container exposes 8000; Koyeb sets `$PORT` and
   `app.py` reads it). Health check path: `/health`.
7. Environment variables:
   - `GATEWAY_MODE` = `simulated`
   - `SMS_SYSTEM_NUMBER` = `7246`
8. Click **Deploy**. Wait for the build (a few minutes, first time).
9. Copy the live URL from the Koyeb dashboard — do NOT guess it.
   It looks like `https://raasta-saathi-ayesha-iftikhar-ahmad.koyeb.app`
   (the exact name is chosen by Koyeb / by you at creation).

## Verify the live URL (do this before Devpost)
```bash
curl https://<your-live-url>/health
# expect: {"ok": true, "system_number": "7246", "mode": "simulated", ...}

curl https://<your-live-url>/
# expect: HTTP 200, the clean test page

curl -X POST https://<your-live-url>/sms/incoming \
  -H "Content-Type: application/json" \
  -d "{\"from\":\"03001234567\",\"to\":\"7246\",\"body\":\"REG M3\"}"
# expect: bilingual "You are registered for M-3..." reply

curl https://<your-live-url>/subscribers
# expect: count 1, M-3, active
```
Then put the exact live URL in Devpost, in `TECHNICAL_REPORT.md`
(replacing `[YOUR-DEPLOYED-LINK]`), and in `SUBMISSION_CHECKLIST.md`.

## Limits to be honest about
- Free tier: 1 service only, 512 MB RAM, 1 GB bandwidth/month — plenty
  for a hackathon demo, not for production traffic.
- No persistent disk: the SQLite database resets when the service
  restarts / redeploys, so registrations reset too. That is fine for
  the demo; say so if a judge asks.
- Koyeb may ask for a GitHub account with some history (anti-abuse).
  If Koyeb blocks the new GitHub account, the fallback is Replit
  Starter (free, no card, 1 published app for 30 days — enough for
  the hackathon): replit.com → sign in with GitHub → Create Repl →
  Import from GitHub → paste this repo URL → Run
  `python3 app.py --host 0.0.0.0 --port $PORT` → Deploy.
