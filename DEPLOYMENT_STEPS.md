# Raasta Saathi — Deployment Steps (for a non-technical user)

**What "deployment" means, in plain words:** right now the system only runs on your laptop. Deployment means putting it on a computer on the internet (Render, free) so anyone can open its link — that link is the "deployed link" Devpost asks for. The system itself does not change.

**What you need before you start:** a GitHub account, a Render account (free, no card), and the `sms-system-deploy.zip` file (the deployment package). Everything else is below, in order. Do Step A, then B, then C, then D. Do not skip a step.

**One important warning:** GitHub Pages **cannot** run this system. GitHub Pages only shows static pages, and this is a Python server. If anyone tells you to use GitHub Pages as the deployed link, that is wrong — use Render (Step B).

---

## Step A — Put the code on GitHub

This is just uploading the files so Render can see them.

### A1. Use the repo you already made, or make a new one
- Go to **github.com** in Chrome and sign in.
- If you already made a repo for this hackathon, open it. **Paste its link to the team — it has never been sent, and everything after this is blocked without it.**
- If you do not have one: click **New repository** (green button, top right). Name it `raasta-saathi`. Set it to **Public**. Do NOT tick "Add a README" or "Add .gitignore" — leave those boxes empty, so the repo starts empty. Click **Create repository**.

### A2. Upload the files (no git needed — this is the easiest way)
1. Unzip `sms-system-deploy.zip` on your laptop. You will see a folder called `sms-system` and a file called `TECHNICAL_REPORT.md`.
2. Open your repo on GitHub. Click **Add file → Upload files** (top right, above the file list).
3. Drag the whole `sms-system` folder into the upload box, and drag `TECHNICAL_REPORT.md` in too. Wait for the upload to finish.
4. In the box at the bottom that says "Commit changes", type:
   ```
   Raasta Saathi SMS system — SOFTCOM '27 submission
   ```
   Click the green **Commit changes** button.
5. Check: on the repo page you should now see the `sms-system` folder. Click it — you should see `app.py` inside it. If `app.py` is there, Step A is done.

### A2 (alternative, if you know git) — upload with commands
Only use this if you already use git. In a black Command Prompt window on your laptop:
```
cd Downloads\raasta-saathi
git init
git add sms-system TECHNICAL_REPORT.md
git commit -m "Raasta Saathi SMS system — SOFTCOM '27 submission"
git branch -M main
git remote add origin https://github.com/<YOUR-USERNAME>/raasta-saathi.git
git push -u origin main
```
Replace `<YOUR-USERNAME>` and `raasta-saathi` with your GitHub username and repo name. If GitHub asks for your password, use a Personal Access Token (GitHub → Settings → Developer settings → Personal access tokens), not your login password.

### A3. Copy the repo link
On the repo page, click the green **Code** button and copy the URL. It looks like:
```
https://github.com/<YOUR-USERNAME>/raasta-saathi
```
That is your **[YOUR-REPO-LINK]**. Write it down — you need it in Step D.

---

## Step B — Deploy it on Render (free)

Render is a website that runs your server for you, for free.

### B1. Make a Render account
1. Go to **render.com** in Chrome. Click **Sign Up**. Sign up with GitHub (easiest — click "Sign up with GitHub" and allow Render to see your repos).
2. No card is needed for the free plan.

### B2. Create the Web Service
1. On the Render dashboard, click **New → Web Service** (top right).
2. It will show a list of your GitHub repos. Find `raasta-saathi` and click **Connect** next to it. If it is not there, click **Configure GitHub App** and allow Render to see that repo.
3. Fill in the settings exactly like this (a screenshot of this page: a form with Name, Language, Branch, Root Directory, Build Command, Start Command):
   - **Name:** `raasta-saathi-sms` — the live link will contain this name.
   - **Language / Environment:** Python
   - **Branch:** `main`
   - **Root Directory:** `sms-system`
   - **Build Command:** `pip install -r requirements.txt` — this installs nothing, because the file is empty by design. The system uses only Python's built-in library.
   - **Start Command:** `python3 app.py --host 0.0.0.0 --port $PORT`
     - Type this exactly. `--host 0.0.0.0` is needed so Render can reach the server. `$PORT` is the port Render gives you — do not type a number like 7246 here, type `$PORT` exactly.
   - **Instance Type:** **Free**
4. Scroll down to **Environment Variables** and add these two (click "Add Environment Variable" for each):
   - Key: `GATEWAY_MODE` — Value: `simulated`
   - Key: `SMS_SYSTEM_NUMBER` — Value: `7246`
   - Do NOT add your real phone number or any password here. Simulated mode sends no real SMS.
5. Click **Create Web Service**.

### B3. Wait and copy the live link
- Render will show a page with logs (lines of text) saying it is building and starting. Wait 1–3 minutes until it says **Live** (green) at the top.
- At the top of that page, under the service name, there is a link like:
  ```
  https://raasta-saathi-sms.onrender.com
  ```
  **Copy that exact link. Do not guess it, do not type it from memory.** That is your **[YOUR-DEPLOYED-LINK]**.

---

## Step C — Test the live link (do not skip this)

Replace `https://YOUR-DEPLOYED-LINK` in every command below with the exact link you copied in Step B3. Keep the `https://` at the start.

**On Windows, use double quotes (`"`) in these commands, not single quotes (`'`). Single quotes break curl on Windows.**

### C1. Open the test page in Chrome
Go to your deployed link in Chrome:
```
https://YOUR-DEPLOYED-LINK/
```
You should see the Raasta Saathi test page. If you see "This site can't be reached", wait 1 minute and try again — the free service may still be waking up.

### C2. Check the health page
In Chrome, go to:
```
https://YOUR-DEPLOYED-LINK/health
```
You should see text like `{"ok": true, "system_number": "7246", ...}`. If you see `ok: true`, the server is running.

### C3. Test registration with curl (Command Prompt)
Open a black Command Prompt window on your laptop. Type this (replace the link, keep the double quotes):
```
curl -s https://YOUR-DEPLOYED-LINK/health
```
You should see the same `ok: true` text as in C2.

Then test registration:
```
curl -s -X POST https://YOUR-DEPLOYED-LINK/sms/incoming -H "Content-Type: application/json" -d "{\"from\":\"03001234567\",\"to\":\"7246\",\"body\":\"REG M3\"}"
```
You should see a reply saying: *"You are registered for M-3. Aap M-3 ke liye register ho gaye hain..."*

### C4. Test the emergency flow with curl
Send these four commands, one at a time, in the same window (same link, same double quotes):
```
curl -s -X POST https://YOUR-DEPLOYED-LINK/sms/incoming -H "Content-Type: application/json" -d "{\"from\":\"03001234567\",\"to\":\"7246\",\"body\":\"EMERGENCY\"}"
```
→ You should get the location options (1–6).
```
curl -s -X POST https://YOUR-DEPLOYED-LINK/sms/incoming -H "Content-Type: application/json" -d "{\"from\":\"03001234567\",\"to\":\"7246\",\"body\":\"2\"}"
```
→ You should get the emergency-type options (1–5).
```
curl -s -X POST https://YOUR-DEPLOYED-LINK/sms/incoming -H "Content-Type: application/json" -d "{\"from\":\"03001234567\",\"to\":\"7246\",\"body\":\"2\"}"
```
→ It should ask for a KM.
```
curl -s -X POST https://YOUR-DEPLOYED-LINK/sms/incoming -H "Content-Type: application/json" -d "{\"from\":\"03001234567\",\"to\":\"7246\",\"body\":\"200\"}"
```
→ You should get: *"Thank you. Your report is saved: Accident at 200KM on M-3..."*

### C5. Check the results
```
curl -s https://YOUR-DEPLOYED-LINK/subscribers
curl -s https://YOUR-DEPLOYED-LINK/reports
curl -s https://YOUR-DEPLOYED-LINK/outbox
```
- `/subscribers` should list `03001234567` on M-3.
- `/reports` should show one yellow ACC report, M-3, km 200.
- `/outbox` should contain the replies and any broadcast alerts.

If any step fails, do this first: wait 60 seconds and try again (the free service may have gone to sleep — the first request after a pause can take 30–60 seconds to wake it up). If it still fails, check the Render dashboard logs for an error, and check that the Start Command in Step B2 is exactly `python3 app.py --host 0.0.0.0 --port $PORT`.

---

## Step D — Put the links in Devpost and the report

### D1. Fill in the placeholders
Replace these everywhere — in `TECHNICAL_REPORT.md`, in the video closing slide, and in Devpost:
- `[YOUR-REPO-LINK]` → the GitHub link from Step A3 (copy it exactly)
- `[YOUR-DEPLOYED-LINK]` → the Render link from Step B3 (copy it exactly)
- `[Team name / members]` → your 3 real team member names

### D2. Submit on Devpost
1. Go to https://softcom-27-hackathon.devpost.com/ and open your submission.
2. Track: **Jugaad 2.0**.
3. Fill in: project title **Raasta Saathi — SMS Hazard Warning for Motorways**, tagline **"One SMS warns a whole motorway route — no internet, no app, no smartphone needed."**, GitHub link, deployed link, video link, and attach `TECHNICAL_REPORT.md`.
4. Before you press submit, open every link from a second phone / a logged-out browser and check: the GitHub link opens and `sms-system/app.py` is there; the deployed link opens the test page and `/health` says `ok: true`; the video plays.
5. Submit. Take a screenshot of the confirmation page. **Deadline: 5 December 2026, 12:00 PM PKT. Late submissions are not considered — submit well before that, because you have to leave early.**

---

## Free-tier things you should know (honest notes)

- **Sleep / wake-up:** Render's free service goes to sleep after a while with no visitors. The first request after a pause can take 30–60 seconds. That is normal — wait and try again once. Do not say the link is broken if it is just waking up.
- **Data resets:** Render's free plan does not keep files between restarts. The database (`sms_system.db`) resets when the service redeploys. That means registrations made on the deployed link are demo data only — they will not survive a redeploy. That is fine for the hackathon demo. Do not claim registrations are permanent on the deployed link. A real production system would use a proper database (e.g. Postgres).
- **GitHub Pages cannot run this:** GitHub Pages only shows static pages. This system is a Python server that must receive messages and keep a database. That is why the deployed link is the Render link, not a GitHub Pages link.
- **Simulated mode on Render:** the deployed link runs in simulated mode (`GATEWAY_MODE=simulated`, system number 7246). No real SMS is sent from Render. Real SMS only happens in real mode, with a gateway Android phone on the same Wi-Fi as a laptop server — see `sms-system/REAL_NUMBER_GATEWAY.md`. Show a real SMS arriving on a phone in the video if you set up the gateway phone; the deployed link is for the Devpost "mandatory deployment" requirement and for testing the logic.

## If you run out of time — minimum order

1. Push `sms-system/` to a public GitHub repo (Step A).
2. Deploy it on Render and copy the live link (Step B).
3. Test `/health` and `REG M3` on the live link (Step C).
4. Submit on Devpost with the GitHub link, deployed link, technical report, and video (Step D).
