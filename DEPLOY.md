# Deploy VoiceDesk (free, Streamlit Community Cloud)

The Streamlit app (`streamlit_app.py`) lets anyone talk to Aria in the browser by voice or text, book
appointments, and see the owner dashboard. Everything here is free.

## What you need (5 minutes)

| Account | Get |
|---|---|
| [github.com](https://github.com) | You already have it (the code is in your repo) |
| [share.streamlit.io](https://share.streamlit.io) | Sign in with GitHub (free) |
| [console.groq.com](https://console.groq.com/keys) | Create API key → copy it (`gsk_...`) |

## Deploy (no terminal needed)

1. Open **https://share.streamlit.io** → **Create app** → **Deploy a public app from GitHub**.
2. Fill in:
   - Repository: `namburakhilbabu-alt/voicedesk-ai-voice-agent`
   - Branch: `main`
   - Main file path: `streamlit_app.py`
   - App URL: pick a name, e.g. `voicedesk-akhil`
3. Click **Advanced settings**:
   - Python version: **3.12**
   - Secrets: paste this, with your real key:
     ```toml
     GROQ_API_KEY = "gsk_your_key_here"
     ```
4. Click **Deploy**. The first build takes about 3-5 minutes.

Open the app → type your name → **🎧 Start call** → Aria greets you → press the 🎤 recorder, speak, press stop
(or type in the box at the bottom). Book an appointment, say goodbye, and the **call insight** appears. The
**📊 Owner dashboard** tab shows the booking and call log.

## Optional: owner alerts on Telegram

App → **⋮ → Settings → Secrets**, add two lines, **Save** (the app restarts by itself):

```toml
GROQ_API_KEY = "gsk_your_key_here"
TELEGRAM_BOT_TOKEN = "7412345678:AAH..."
TELEGRAM_CHAT_ID = "987654321"
OWNER_ALERTS = "all"
```

How to get them:
1. In Telegram, message **@BotFather** → `/newbot` → follow the steps → copy the token.
2. Open your new bot (link in BotFather's message) → **Start** → send `hi`.
3. In Chrome open `https://api.telegram.org/bot<TOKEN>/getUpdates` with your token in place of `<TOKEN>`
   (no `< >`, keep the word `bot` in front). Copy the number after `"chat":{"id":`.
4. `OWNER_ALERTS = "all"` sends every call; leave it out to get only important ones (hot leads, complaints).

Gmail and Twilio keys are not needed here: email is optional, and real phone calls need the full app (below).

## Updating

Push to GitHub and the Streamlit app updates by itself. To force it: app → **⋮ → Reboot app**.

## Run it on your laptop (optional, VS Code terminal on Windows)

```powershell
cd D:\JOB
git clone https://github.com/namburakhilbabu-alt/voicedesk-ai-voice-agent.git VoiceDesk
cd VoiceDesk
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
notepad .env
```

Put `GROQ_API_KEY=gsk_...` in `.env`, save, then:

```powershell
.venv\Scripts\python -m streamlit run streamlit_app.py
```

It opens http://localhost:8501. Stop it with Ctrl+C.

## If something goes wrong

| You see | Do this |
|---|---|
| "No AI key yet" | Settings → Secrets → add `GROQ_API_KEY = "gsk_..."` (with quotes) → Save |
| "The AI key is missing or wrong" | Create a new key at console.groq.com/keys and replace it in Secrets |
| "rate limit" | Groq's free tier is per minute: wait a minute and try again |
| The 🎤 recorder doesn't work | Allow the microphone in the browser (lock icon next to the address), or type instead |
| No sound from Aria | Click the play button on the audio player (some browsers block autoplay) |
| App shows "Zzz, this app has gone to sleep" | Free apps sleep when unused; click **Yes, get this app back up** and wait a minute |
| Build fails | App → **Manage app** (bottom right) shows the log; check Python is 3.12 in Settings |
| `python` is not recognized (laptop) | Use `py` instead of `python` |
| `git clone` says the folder already exists | `cd D:\JOB\VoiceDesk`, then `git fetch origin` and `git reset --hard origin/main` |

Demo data (bookings, call log) resets when the app restarts. The app limits browser calls to 30 a day in total
and 3 per visitor, so nobody can use up your free Groq quota.

## Real phone calls (not on Streamlit)

Twilio has to reach the app during a call, which Streamlit doesn't allow. To show phone calls, run the full app
on your laptop with a free cloudflared tunnel (README → *Getting started*, step 3) and fill the Twilio keys in
`.env`. A Twilio trial only calls numbers you've verified in the Twilio console.
