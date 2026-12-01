"""VoiceDesk on Streamlit: talk to Aria in the browser (voice or text), see bookings and owner alerts.

Run locally:   streamlit run streamlit_app.py
Deploy free:   Streamlit Community Cloud (see DEPLOY.md). Put GROQ_API_KEY in the app's Secrets.

Same brain, MCP tools and database as app.py. Real phone calls need app.py on a server that Twilio can
reach (Streamlit can't receive Twilio's webhooks), so this version offers the browser call.
"""

import asyncio
import hashlib
import json
import os
import tempfile
import threading

import streamlit as st

# Streamlit Cloud keeps keys in st.secrets: copy them into the environment before config.py reads it.
try:
    for _key, _value in st.secrets.items():
        if isinstance(_value, (str, int, float, bool)):
            os.environ.setdefault(_key, str(_value))
except Exception:  # noqa: BLE001 - no secrets file locally is fine (.env is used instead)
    pass
os.environ.setdefault("LLM_PROVIDER", "groq")  # free by default

import config  # noqa: E402
import db  # noqa: E402
import voice  # noqa: E402
from agent import Receptionist, ToolBox, wrap_up  # noqa: E402

TIMEOUT_S = 90
REASONS = ["General check-up", "Teeth cleaning", "Tooth pain", "Braces / aligners", "Teeth whitening",
           "Dental implant", "Price enquiry", "Something else"]
TRY_SAYING = ["Yes, now is fine.", "How much do braces cost?", "Do you have something tomorrow evening?",
              "6 PM works.", "No, that's all. Thanks!"]

st.set_page_config(page_title=f"{config.BUSINESS_NAME}: AI Receptionist", page_icon="🦷", layout="wide")


# ---------------------------------------------------------------- one shared event loop + MCP tools

@st.cache_resource
def _loop() -> asyncio.AbstractEventLoop:
    """The async clients (LLM, MCP) must always run on the same event loop, so keep one alive in a thread."""
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    return loop


def run(coro, timeout: float = TIMEOUT_S):
    future = asyncio.run_coroutine_threadsafe(coro, _loop())
    try:
        return future.result(timeout)
    except TimeoutError:
        future.cancel()
        raise TimeoutError(f"no answer within {int(timeout)} seconds") from None


@st.cache_resource
def _toolbox() -> ToolBox:
    db.init_db()
    box = ToolBox()
    run(box.start(), timeout=60)
    return box


def visitor_id() -> str:
    """Anonymous per-visitor ID (hash of the IP) for the demo limits."""
    ip = ""
    try:
        ip = (st.context.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    except Exception:  # noqa: BLE001
        pass
    seed = ip or st.session_state.setdefault("_sid", os.urandom(8).hex())
    return hashlib.sha256(f"voicedesk:{seed}".encode()).hexdigest()[:16]


def clean_phone(raw: str) -> str:
    digits = "".join(ch for ch in (raw or "") if ch.isdigit() or ch == "+")
    return "+91" + digits if len(digits) == 10 and digits.isdigit() else digits


def friendly(e: Exception) -> str:
    msg = str(e)
    if isinstance(e, TimeoutError):
        return "The AI took too long to answer. Please try again."
    if "GROQ_API_KEY" in msg or "ANTHROPIC_API_KEY" in msg or "401" in msg or "invalid_api_key" in msg:
        return "The AI key is missing or wrong. Add GROQ_API_KEY in the app's Secrets (see DEPLOY.md)."
    if "rate" in msg.lower() and "limit" in msg.lower():
        return "The free AI tier is busy (rate limit). Wait a minute and try again."
    return f"Something went wrong: {msg}"


# ---------------------------------------------------------------- call actions

def start_call():
    ss = st.session_state
    ss.pop("last_conv", None)  # never show the previous call's transcript under a new call
    name, phone_no = ss.get("f_name") or "", ss.get("f_phone") or ""
    email, reason = ss.get("f_email") or "", ss.get("f_reason") or REASONS[0]
    st.session_state.insight = None
    if st.session_state.get("conv"):
        end_call()
        st.session_state.insight = None
    if not name.strip():
        st.session_state.error = "Please enter your name first."
        return
    visitor = visitor_id()
    if db.usage_today("browser_call", visitor) >= config.MAX_BROWSER_CALLS_PER_VISITOR:
        st.session_state.error = "You've used today's demo calls. Please come back tomorrow."
        return
    if db.usage_today("browser_call") >= config.MAX_BROWSER_CALLS_PER_DAY:
        st.session_state.error = "Today's demo call limit is reached. Please try again tomorrow."
        return
    try:
        conv = Receptionist(_toolbox(), "browser", name.strip(), clean_phone(phone_no) or "not given",
                            email.strip(), reason)
        greeting = run(conv.start())
    except Exception as e:  # noqa: BLE001
        st.session_state.error = friendly(e)
        return
    db.record_usage(visitor, "browser_call")
    st.session_state.conv = conv
    st.session_state.audio = speech(greeting)


def say(text: str):
    conv = st.session_state.get("conv")
    text = (text or "").strip()
    if conv is None or not text:
        return
    try:
        reply = run(conv.reply(text))
    except Exception as e:  # noqa: BLE001
        st.session_state.error = friendly(e)
        return
    st.session_state.audio = speech(reply)
    if conv.ended:
        end_call()


def end_call():
    conv = st.session_state.pop("conv", None)
    if conv is None:
        return
    try:
        st.session_state.insight = run(wrap_up(conv))
    except Exception as e:  # noqa: BLE001
        st.session_state.error = friendly(e)


def speech(text: str) -> bytes | None:
    """Aria's reply as MP3 bytes (None if text-to-speech is unavailable; the chat still works)."""
    try:
        path = run(voice.speak(text), timeout=30)
    except Exception:  # noqa: BLE001
        return None
    if not path:
        return None
    try:
        with open(path, "rb") as f:
            return f.read()
    finally:
        os.unlink(path)


def heard(audio) -> str:
    """Speech to text for a recording from st.audio_input."""
    data = audio.getvalue()
    if len(data) > 10_000_000:
        st.session_state.error = "That recording is too long. Please keep it under a minute."
        return ""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(data)
        path = f.name
    try:
        return run(voice.transcribe(path), timeout=60)
    except Exception as e:  # noqa: BLE001
        st.session_state.error = f"Couldn't understand the audio. Try again or type. ({friendly(e)})"
        return ""
    finally:
        os.unlink(path)


# ---------------------------------------------------------------- page

st.title(f"🦷 {config.BUSINESS_NAME}")
st.markdown(f"Talk to **{config.AGENT_NAME}**, our AI receptionist: questions answered and appointments booked "
            "in under two minutes. *VoiceDesk demo with sample clinic data.*")

if not (config.GROQ_API_KEY or config.ANTHROPIC_API_KEY):
    st.error("No AI key yet. Add `GROQ_API_KEY` in the app's **Settings → Secrets** (free key from "
             "https://console.groq.com/keys), then reboot the app.")
    st.stop()

call_tab, dash_tab, how_tab = st.tabs(["🎧 Talk to Aria", "📊 Owner dashboard", "🔌 How it works"])

with call_tab:
    left, right = st.columns([2, 3], gap="large")
    conv = st.session_state.get("conv")

    with left:
        st.subheader("Your details")
        st.text_input("Your name", placeholder="Priya Sharma", key="f_name")
        st.text_input("Mobile number (optional)", placeholder="+91 98765 43210", key="f_phone")
        st.text_input("Email (optional)", placeholder="For the booking confirmation", key="f_email")
        st.selectbox("What can we help with?", REASONS, key="f_reason")
        if conv is None:
            st.button("🎧 Start call", type="primary", width="stretch",
                      on_click=start_call)
        else:
            st.button("🔴 Hang up", width="stretch", on_click=end_call)
        st.caption("Try saying: " + " → ".join(f"*{t}*" for t in TRY_SAYING))

    with right:
        if error := st.session_state.pop("error", None):
            st.warning(error)

        if conv is None and not st.session_state.get("insight"):
            st.info(f"Enter your name and press **Start call**. {config.AGENT_NAME} will greet you; "
                    "then speak with the 🎤 recorder or type.")

        shown = conv or st.session_state.get("last_conv")
        if shown is not None:
            for t in shown.transcript:
                if t["role"] == "caller":
                    st.chat_message("user").write(t["text"])
                elif t["role"] == "agent":
                    st.chat_message("assistant", avatar="🦷").write(t["text"])
                else:
                    with st.chat_message("assistant", avatar="🔧"):
                        st.caption(f"MCP tool: {t['name']}")
                        st.code(t["text"][:600], language=None)

        if audio := st.session_state.pop("audio", None):
            st.audio(audio, format="audio/mp3", autoplay=True)

        if conv is not None:
            st.session_state.last_conv = conv
            n = st.session_state.get("mic_n", 0)
            recording = st.audio_input("🎤 Record your reply, then stop", key=f"mic_{n}")
            if recording is not None:
                st.session_state.mic_n = n + 1  # a fresh recorder next time
                with st.spinner(f"{config.AGENT_NAME} is listening..."):
                    words = heard(recording)
                    if words:
                        say(words)
                st.rerun()
            typed = st.chat_input("...or type your reply")
            if typed:
                with st.spinner(f"{config.AGENT_NAME} is thinking..."):
                    say(typed)
                st.rerun()

        insight = st.session_state.get("insight")
        if insight:
            st.subheader("📋 Call insight")
            if insight["alerted"]:
                st.success("Sent to the owner (worth their attention)")
            else:
                st.info("Logged only (routine call, owner not disturbed)")
            lead = {"hot": "🔥 Hot", "warm": "🌤 Warm", "cold": "❄️ Cold"}[insight["lead_score"]]
            c1, c2, c3 = st.columns(3)
            c1.metric("Lead", lead)
            c2.metric("Outcome", insight["outcome"].replace("_", " "))
            c3.metric("Mood", insight["sentiment"])
            st.markdown(f"**Summary:** {insight['summary']}")
            if insight["alerted"] and insight.get("alert_reason"):
                st.markdown(f"**Why the owner sees it:** {insight['alert_reason']}")
            st.markdown(f"**Next step:** {insight['suggested_follow_up']}")

with dash_tab:
    _toolbox()  # makes sure the database exists
    st.caption("What the clinic owner sees. Phone numbers are masked. Demo data resets when the app restarts.")
    st.button("🔄 Refresh")

    def mask(text):
        import re
        return re.sub(r"\+\d{4,}(\d{4})", lambda m: "+••••••" + m.group(1), text or "")

    st.markdown("**📲 Owner alerts**")
    st.dataframe([{"Time": r["created_at"][5:16].replace("T", " "), "Priority": r["priority"],
                   "Message": mask(r["message"]), "Delivered via": r["delivered_via"]}
                  for r in db.owner_messages()], width="stretch", hide_index=True)
    st.markdown("**📞 Call log**")
    calls = []
    for r in db.recent_calls():
        i = json.loads(r["insight"] or "{}")
        calls.append({"Time": r["started_at"][5:16].replace("T", " "), "Caller": r["name"],
                      "Lead": i.get("lead_score"), "Outcome": (i.get("outcome") or "").replace("_", " "),
                      "Alerted": "✅" if r["alerted"] else "", "Summary": i.get("summary")})
    st.dataframe(calls, width="stretch", hide_index=True)
    st.markdown("**🗓️ Upcoming appointments**")
    st.dataframe([{"Date": r["date"], "Time": r["time"], "Name": r["name"], "Service": r["service"],
                   "Phone": mask(r["phone"]), "Status": r["status"]} for r in db.upcoming_appointments()],
                 width="stretch", hide_index=True)

with how_tab:
    st.markdown(f"""
**How VoiceDesk works**

1. **You speak** (or type). Groq Whisper turns your voice into text.
2. **The AI agent** ({config.model_name()}) decides what to do and uses the clinic's tools over the
   **Model Context Protocol (MCP)**: check availability, book, find or cancel appointments, answer from the FAQ,
   alert the owner.
3. **{config.AGENT_NAME} answers** out loud (Edge-TTS).
4. **After the call** the AI writes a structured insight (need, outcome, mood, lead score). Only calls worth the
   owner's time are pushed to their Telegram; the rest are logged on the dashboard.

The full version (`app.py`) also **phones customers back** through Twilio. That part needs a server Twilio can
reach, so this Streamlit demo uses the browser call.
""")
