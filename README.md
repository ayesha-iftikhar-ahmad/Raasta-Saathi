# Raasta Saathi — SMS Hazard Warnings for Pakistani Motorway Drivers

**SOFTCOM '27 · Jugaad 2.0**

Raasta Saathi sends SMS hazard warnings to Pakistani motorway drivers — fog, accidents, broken trucks — on routes M-1, M-2, M-3, M-4, M-5 and M-11. No app, no internet, no account. One SMS registration for life.

## How it works

1. Send `REG M3` once — you are registered for M-3, for life.
2. To report a hazard, send `EMERGENCY`, then reply with numbers only: location (1-6) → type (1-5) → km (e.g. `200`).
3. Everyone on that route gets a bilingual alert (English + Urdu). One report = yellow (unconfirmed). A second, different driver reporting the same place = red (confirmed) and NHMP 130 is notified (logged only). Warnings expire after 45 minutes. No route / no km = no warning.

## What's in this repo

- `app.py` — the SMS system server (Python standard library only)
- `index.html` — the clean test page / demo interface
- `requirements.txt` — empty on purpose: stdlib only, nothing to install
- `render.yaml` — Render deployment file (ABANDONED — Render needs a card even on Free; see `KOYEB_DEPLOY.md`)
- `Dockerfile` + `KOYEB_DEPLOY.md` — **deploy on Koyeb: free, no card, no premium** (see below)
- `Procfile` — `web: python3 app.py --host 0.0.0.0 --port $PORT`
- `tests/` — 6 test suites, **188/188 pass**
- `TECHNICAL_REPORT.md` — the technical document for the judges
- `PRESENTATION_POINTS.md` — slides, demo script and judge Q&A
- `CRITIQUE_FINAL.md` — honest judging against the Jugaad 2.0 criteria
- `DEPLOYMENT_STEPS.md`, `SUBMISSION_CHECKLIST.md`
- `sms-system-final.zip` — the same project as a zip, for offline use

## Deploy it (free, no card)
**Deployment status, 5 Dec 2026, 12:00 PM PKT:** Render asked for a card, Koyeb has no free tier (paid only), Replit Starter plan ended. PythonAnywhere free Beginner account is being created — live link to follow. Demo video and laptop test page work now.

## Demo video
https://drive.google.com/drive/folders/1z2MVDljQ5SO4WjMyNyfEKiIUal5fVSVZ?usp=sharing

## Contributors
- Muneeb — team lead
- Ayeza Shakeel — [@Ayeza1](https://github.com/Ayeza1)
- Zainab Sultan — [@Zainabsultan_2005](https://github.com/Zainabsultan_2005)
- Ayesha Iftikhar — repo owner, [@ayesha-iftikhar-ahmad](https://github.com/ayesha-iftikhar-ahmad)

## Run it locally

Python 3.12, no pip packages needed.

```bash
python app.py --host 0.0.0.0 --port 7246
```

Test page: http://127.0.0.1:7246/

## Deploy it (Render, free)

1. On render.com, New → Web Service → connect this repo.
2. Render reads `render.yaml` automatically: Python, free plan, start command `python3 app.py --host 0.0.0.0 --port $PORT`.
3. Environment is already in `render.yaml`: `GATEWAY_MODE=simulated`, `SMS_SYSTEM_NUMBER=7246`.
4. Open the live URL it gives you — `/health` should return `{"ok": true}`.

## Tests

```bash
python3 -m tests.test_part1        # 18/18
python3 -m tests.test_part2        # 54/54
python3 -m tests.test_part3        # 39/39
python3 -m tests.test_real_gateway  # 34/34
python3 -m tests.test_simple_gateway  # 26/26
python3 -m tests.test_auto_incoming   # 17/17
```

Total: **188/188 pass, 0 failed.**
