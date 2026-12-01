<div align="center">

# 📞 VoiceDesk

### An AI voice agent that calls your customers back, books appointments, and tells the owner what matters

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Claude](https://img.shields.io/badge/AI-Claude_Haiku_5.5-D97757?style=for-the-badge)
![MCP](https://img.shields.io/badge/Tools-MCP-111111?style=for-the-badge)
![Twilio](https://img.shields.io/badge/Calls-Twilio-F22F46?style=for-the-badge&logo=twilio&logoColor=white)
![Gradio](https://img.shields.io/badge/UI-Gradio-F97316?style=for-the-badge)
![Status](https://img.shields.io/badge/Version-v1_(MVP)-6a11cb?style=for-the-badge)

</div>

---

A customer leaves their number on a clinic's website. Within a minute, **Aria**, an AI receptionist, **rings their
phone**, answers their questions, and **books an appointment**. When the call ends, Aria writes a short insight,
and **only the calls that need attention** (a hot lead, an unhappy customer, an emergency) are pushed to the
owner's Telegram.

The demo business is a dental clinic, but the same pattern fits salons, restaurants, real estate, or any business
that loses leads because nobody calls back fast enough.

> **About this version.** VoiceDesk v1 is intentionally simple: about 1,300 lines of readable Python, built to show
> the complete idea end to end. Voice agent, MCP tools, phone calls, and owner alerts all work. It's designed to be
> extended, and the [roadmap](#-roadmap) lists the planned upgrades.

## ✨ Features

| | |
|---|---|
| 📱 **Real call-backs** | Aria calls the customer's phone through Twilio, speaks with a natural Indian-English voice, and listens |
| 🎧 **Browser call** | The same conversation in the browser, for anyone without a phone handy |
| 🤖 **Agentic tool use** | Claude decides when to check slots, book, cancel, or look up the FAQ; nothing is hard-coded |
| 🔌 **MCP server** | All tools are exposed over the Model Context Protocol, so Claude Desktop, Claude Code, or Cursor can use them too |
| 💬 **FAQ answers (RAG)** | Prices, timings, location, and insurance are answered from the clinic's own knowledge file |
| 🧠 **Call insights** | After each call: summary, outcome, mood, and lead score (hot / warm / cold) as structured output |
| 📲 **Smart owner alerts** | Only calls worth the owner's time reach Telegram; routine calls are logged on the dashboard |
| 📊 **Live tracker + dashboard** | Requested → calling you → on the call → summary; plus bookings, call log, and alerts |
| ✅ **Responsible by design** | Consent before calling, AI disclosure, call limits, masked numbers, signed webhooks |

## 🏗️ Architecture

Four simple layers, each in its own file:

```mermaid
flowchart TB
    customer(["📱 Customer"])
    subgraph door["1 · Front door"]
        web["app.py<br/>web page · tracker · dashboard"]
        phone["phone.py<br/>Twilio calls + webhooks"]
    end
    subgraph brain["2 · Brain"]
        agent["agent.py<br/>Claude conversation loop<br/>+ after-call insight"]
    end
    subgraph hands["3 · Hands: MCP server"]
        mcp["mcp_server.py<br/>check_availability · book_appointment<br/>find / cancel_appointment · answer_faq · notify_owner"]
    end
    subgraph store["4 · Storage and messages"]
        db[("db.py · SQLite")]
        notify["notify.py · Telegram · Gmail"]
    end
    desktop(["Claude Desktop / Claude Code"])

    customer <--> phone
    customer <--> web
    phone --> agent
    web --> agent
    agent <-->|MCP| mcp
    desktop <-->|MCP| mcp
    mcp --> db
    mcp --> notify
```

**The key idea:** Claude never touches the database directly. It decides *what* to do and asks the MCP server's
tools to do it. Because the tools sit behind MCP, other AI apps can reuse them with no extra code. For example,
the owner can ask Claude Desktop *"What bookings do I have tomorrow?"*

## 🔄 How a call flows

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant W as Web page
    participant P as phone.py
    participant T as Twilio
    participant A as Agent (Claude)
    participant M as MCP server
    participant O as Owner

    C->>W: Request a call back (name, number, consent)
    P->>T: Place the call (checked every 5 s)
    T->>C: 📱 Ring
    C->>T: Picks up
    T->>P: Webhook: answered
    P->>A: Start the conversation
    A-->>T: "Hi Priya, this is Aria, Smile Dental's AI assistant…"
    T->>C: 🔊 Speaks
    loop Until goodbye
        C->>T: Speaks
        T->>P: Webhook: speech as text
        P->>A: Customer said…
        A->>M: Tool call (check_availability, book_appointment…)
        M-->>A: Result
        A-->>T: Reply (say it, then listen)
        T->>C: 🔊 Speaks
    end
    T->>P: Webhook: call ended
    P->>A: Wrap up
    A->>A: Transcript → structured insight
    A->>M: notify_owner (only if it matters)
    M->>O: 📲 "🔥 HOT LEAD: braces consultation booked"
    W-->>C: ✅ Tracker: call complete
```

### The same flow in the code

| Step | What happens | Where |
|---|---|---|
| **Startup** | Create tables, launch the MCP server and connect to it, start the call scheduler | `app.lifespan()` → `db.init_db()`, `ToolBox.start()`, `phone.scheduler_loop()` |
| **Request** | Clean the number, check consent and limits, save the request; the tracker polls every 2 s | `app.request_phone_call()`, `phone.can_call()`, `app.track_request()` |
| **Dial** | Ask Twilio to ring the customer, with webhook URLs for "answered" and "ended" | `phone.place_due_calls()` → `phone.place_call()` |
| **Talk** | Verify each Twilio webhook, pass the words to the agent, reply with TwiML (`Say` + `Gather`, or `Hangup`) | `phone.answer()`, `phone.turn()` |
| **Think** | Claude reads the conversation and tool list, calls tools over MCP until it has a reply, and uses `end_call` when done | `Receptionist._turn()` → `ToolBox.call()` → `mcp_server.py` |
| **Wrap up** | Transcript → `CallInsight` (structured output); alert the owner only if needed; save everything | `agent.wrap_up()`, `notify_owner`, `db.save_call()` |

The **browser call** uses the same brain and wrap-up. Only the voice changes: Groq Whisper and Edge-TTS
(`voice.py`) instead of Twilio.

## 🧰 Tech stack

| Part | Technology |
|---|---|
| AI agent | Claude Haiku 5.5 via the `anthropic` SDK: tool use and structured outputs |
| Tools | Model Context Protocol (`mcp`): MCP server and MCP client |
| Phone calls | Twilio Programmable Voice: outbound calls, TwiML, speech recognition, neural TTS |
| Browser voice | Groq Whisper (speech-to-text), Edge-TTS (text-to-speech) |
| Web app | Gradio on FastAPI and Uvicorn |
| Storage | SQLite |
| Notifications | Telegram Bot API, Gmail SMTP |
| Tunnel for webhooks | cloudflared |

## 📁 Project structure

```
├── app.py            # web page, live tracker, browser call, owner dashboard, server startup
├── agent.py          # the brain: Claude + MCP client, conversation loop, call insights
├── groq_llm.py       # optional free LLM (LLM_PROVIDER=groq), same interface as Claude
├── mcp_server.py     # the clinic's tools, served over MCP
├── phone.py          # Twilio: scheduling calls and handling webhooks
├── voice.py          # browser speech-to-text and text-to-speech
├── db.py             # SQLite tables and queries
├── notify.py         # Telegram and Gmail
├── config.py         # settings from .env
├── faq.md            # clinic knowledge the agent answers from
├── Dockerfile        # container for the full app (phone calls) on any Docker host
├── streamlit_app.py  # Streamlit version of the demo (free hosting on Streamlit Community Cloud)
├── DEPLOY.md         # simple deploy guide (Windows-friendly)
└── tests/
    ├── test_flow.py          # end-to-end test with a scripted Claude (no keys needed)
    └── test_groq_adapter.py  # the free Groq provider with a fake Groq API
```

---

## 🚀 Getting started

### 1. Install

Requires **Python 3.10+**.

```bash
git clone https://github.com/namburakhilbabu-alt/voicedesk-ai-voice-agent.git
cd voicedesk-ai-voice-agent
python -m venv .venv
```

| | Windows (PowerShell) | macOS / Linux |
|---|---|---|
| Activate | `.venv\Scripts\activate` | `source .venv/bin/activate` |
| Install | `pip install -r requirements.txt` | `pip install -r requirements.txt` |
| Settings | `copy .env.example .env` | `cp .env.example .env` |

Run the end-to-end test (no keys needed):

```bash
python tests/test_flow.py           # → ALL PASSED ✅
python tests/test_groq_adapter.py   # → ALL PASSED ✅
```

### 2. Configure

Add your keys to `.env`. You need one AI key: **Groq (free)** with `LLM_PROVIDER=groq`, or Anthropic for Claude.
Each other service switches on one feature.

| Service | Unlocks | Keys | Cost |
|---|---|---|---|
| [Groq](https://console.groq.com) | The AI for free (`LLM_PROVIDER=groq`) **and** speaking in the browser call | `GROQ_API_KEY` | Free tier |
| [Anthropic](https://console.anthropic.com) | The AI with Claude (default provider) | `ANTHROPIC_API_KEY` | About $0.005 per call |
| [Twilio](https://www.twilio.com/try-twilio) | Real phone calls | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` | Free trial credit |
| [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) | Public URL so Twilio can reach the app | `PUBLIC_URL` | Free |
| Telegram ([@BotFather](https://t.me/BotFather)) | Owner alerts | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Free |
| [Gmail app password](https://myaccount.google.com/apppasswords) | Booking confirmation emails | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | Free |

<details>
<summary><b>Setup steps for each service</b></summary>

**Anthropic:** sign up at [console.anthropic.com](https://console.anthropic.com), add a few dollars of credit, then
API Keys → Create Key → `ANTHROPIC_API_KEY`.

**Twilio**
1. Sign up at [twilio.com/try-twilio](https://www.twilio.com/try-twilio) (you verify your own mobile number).
2. Console → **Get a phone number**, then copy the **Account SID**, **Auth Token**, and number into `.env`.
3. To call Indian numbers, search the Console for **Geo permissions** and enable **India**.
4. Trial accounts can only call **Verified Caller IDs** and play a short trial message before the call starts.

**cloudflared:** install it (`winget install --id Cloudflare.cloudflared` or `brew install cloudflared`), run
`cloudflared tunnel --url http://localhost:7860`, and put the printed `https://….trycloudflare.com` address in
`PUBLIC_URL`. The address changes each time cloudflared restarts.

**Telegram**
1. Message **@BotFather** → `/newbot` → copy the token into `TELEGRAM_BOT_TOKEN`.
2. Open your bot, press **Start**, send any message.
3. Open `https://api.telegram.org/bot<TOKEN>/getUpdates`; the number after `"chat":{"id":` is `TELEGRAM_CHAT_ID`.
4. Set `OWNER_ALERTS=all` to receive every call, not only the important ones.

**Gmail:** turn on 2-Step Verification, create an app password at
[myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords), and set `GMAIL_ADDRESS` and
`GMAIL_APP_PASSWORD`.

**Groq:** sign up at [console.groq.com](https://console.groq.com) → API Keys → `GROQ_API_KEY`. Add
`LLM_PROVIDER=groq` to run the receptionist on Groq's free `openai/gpt-oss-20b` (change it with `GROQ_MODEL`).

</details>

### 3. Run

```bash
python app.py                                      # → http://localhost:7860
cloudflared tunnel --url http://localhost:7860     # second terminal, for phone calls
streamlit run streamlit_app.py                     # or: the Streamlit version (browser call only)
```

Open **http://localhost:7860**, enter your name and number, tick the consent box, and click
**📞 Request a call back**. Your phone rings within about 10 seconds.

Try this conversation:
> *"Yes, now is fine."* → *"I'm thinking about getting braces. How much do they cost?"* →
> *"Do you have something tomorrow evening?"* → *"6 PM works."* → *"No, that's all. Thanks!"*

The tracker reaches **Call summary**, Telegram receives a 🔥 hot-lead alert, and the **Owner dashboard** tab shows
the booking, call log, and alert.

### 4. Connect the MCP server to Claude

**Claude Code**
```bash
claude mcp add voicedesk -- /full/path/to/.venv/bin/python /full/path/to/mcp_server.py
```

**Claude Desktop** (Settings → Developer → Edit Config)
```json
{
  "mcpServers": {
    "voicedesk": {
      "command": "/full/path/to/.venv/bin/python",
      "args": ["/full/path/to/mcp_server.py"]
    }
  }
}
```
Then ask: *"What bookings do I have tomorrow?"* or *"Summarize today's calls."*

### 5. Host it for free (Streamlit Community Cloud)

`streamlit_app.py` is a Streamlit version of the demo: talk to Aria in the browser by voice or text, and watch
bookings, call insights, and owner alerts on the dashboard. It uses the same agent, MCP tools, and database as
`app.py`, and runs free on [Streamlit Community Cloud](https://share.streamlit.io) with the free Groq model.

1. **share.streamlit.io** → sign in with GitHub → **Create app** → *Deploy a public app from GitHub*.
2. Repository `namburakhilbabu-alt/voicedesk-ai-voice-agent`, branch `main`, main file `streamlit_app.py`.
3. **Advanced settings** → Python **3.12** → Secrets:
   ```toml
   GROQ_API_KEY = "gsk_..."
   ```
   (Optional: `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` for owner alerts.)
4. **Deploy.** The first build takes a few minutes.

**[DEPLOY.md](DEPLOY.md)** has the beginner walkthrough for Windows, every optional key, and a troubleshooting
table.

**What about real phone calls?** Twilio has to reach the app over public HTTPS (`/twilio/answer`,
`/twilio/turn`, `/twilio/status`) during a call, and a background loop places the call-backs. Streamlit can't
expose those routes, so phone calls need the full `app.py`: run it locally with cloudflared (section 3), or on any
host that runs the included `Dockerfile` with the `.env` keys set as environment variables and `PUBLIC_URL` set to
the host's HTTPS address.


<details>
<summary><b>🛠️ Troubleshooting</b></summary>

| Problem | Fix |
|---|---|
| *"ANTHROPIC_API_KEY is not set"* | Keep `.env` next to `app.py` and restart the app after editing it, or set `LLM_PROVIDER=groq` to use the free Groq model |
| Groq *"rate limit"* errors | The free tier allows a limited number of tokens per minute; wait a minute, or set `GROQ_MODEL` to another Groq model |
| Mic doesn't record | Open `http://localhost:7860` (not an IP address) and allow microphone access |
| *"Phone calls are not set up"* | Set all three `TWILIO_*` values and `PUBLIC_URL`, then restart |
| Twilio error about unverified numbers | Trial accounts can only call Verified Caller IDs |
| Twilio error about geo permissions | Enable the destination country under Geo permissions |
| Phone says *"an application error has occurred"* | `PUBLIC_URL` is outdated (cloudflared restarted) or the app isn't running |
| No Telegram message | Message your bot first and check the chat ID; routine calls need `OWNER_ALERTS=all` |
| Port 7860 in use | Add `PORT=7861` to `.env` |

</details>

---

## 🗺️ Roadmap

v1 keeps things simple so the whole system is easy to follow. Planned upgrades:

- [ ] **Real-time streaming voice:** Twilio Media Streams with streaming speech-to-text and text-to-speech, for
  sub-second replies and the ability to interrupt Aria mid-sentence
- [ ] **Hindi and Hinglish conversations,** with Indian-language voices
- [ ] **Indian caller ID:** a registered 160-series number with DLT compliance through an Indian telecom provider
- [ ] **WhatsApp confirmations and reminders** instead of email
- [ ] **Calendar sync** with Google Calendar or the clinic's booking software
- [ ] **Smarter RAG:** embeddings and a vector store instead of keyword search
- [ ] **Multi-business setup:** one deployment serving many clinics, each with its own FAQ, hours, and owner
- [ ] **Phone number verification (OTP)** before the first call, so only the number's owner can request it
- [ ] **Production storage and monitoring:** Postgres, persistent data, and call analytics
- [ ] **Conversation quality evals:** scripted test calls scored automatically

## 🔒 Security and cost controls

A public demo runs on *your* API keys, so every visitor's call is billed to you. VoiceDesk caps that in the app:

| Limit | Default | Setting |
|---|---|---|
| Browser calls, all visitors together | 30 per day | `MAX_BROWSER_CALLS_PER_DAY` |
| Browser calls per visitor | 3 per day | `MAX_BROWSER_CALLS_PER_VISITOR` |
| Phone calls, all visitors together | 10 per day | `MAX_PHONE_CALLS_PER_DAY` |
| Phone calls per visitor | 2 per day | `MAX_PHONE_CALLS_PER_VISITOR` |
| Calls to the same phone number | 2 per day | `MAX_CALLS_PER_NUMBER` |
| Phone call length (Twilio hangs up) | 4 minutes | `MAX_CALL_SECONDS` |
| Conversation turns per call | 12 | `MAX_TURNS_PER_CALL` |
| Length of a typed message | 500 characters | `MAX_MESSAGE_CHARS` |
| Confirmation emails | 5 per hour | `MAX_EMAILS_PER_HOUR` |
| Numbers allowed to be called | anyone | `ALLOWED_PHONE_NUMBERS` |

Visitors are told apart by a hash of their IP address; raw IPs are never stored. Every Twilio webhook is checked
against Twilio's signature, phone numbers are masked on the dashboard, and owner-only MCP tools are kept away from
the agent. Aria asks for consent before calling and introduces herself as an AI assistant.

**Before you share a public link:**
- Set a monthly **spend limit** in the Anthropic Console (for example $5). This is the hard cap on your AI bill.
- Keep Twilio on a **prepaid balance with auto-recharge off**, and allow only the countries you need under
  **Geo permissions**.
- Store keys as **Secrets** on your host, never in the code or in public variables.

A production deployment in India would also need a registered calling number with DLT registration,
calling-hours limits, and DPDP Act compliance.

---

<div align="center">

Built by **[Akhil Babu Nambur](https://github.com/namburakhilbabu-alt)** · Questions and ideas welcome via issues

</div>
