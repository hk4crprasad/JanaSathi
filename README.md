# JanaSathi AI – Your Voice, Your Rights

**ଜନସାଥୀ AI** is a voice-first civic complaint assistant for rural Odisha. A villager taps one big mic button and describes a problem out loud — broken water supply, potholes, dead streetlights, power cuts, blocked drains — in **Odia, Hindi or English (or a mix)**. JanaSathi asks short follow-up questions by voice, reads back a formal complaint, and hands over a **PDF in Odia + English**, copyable text, and the **official channels to submit it**.

**Live demo: https://janasathi.phirmy.com** (real Sarvam voice — open on a phone and tap the mic)

Built for the Scaler × Wispr Flow hackathon *"India Runs on Voice"* — theme: Public infrastructure and civic services.

| Phone (360 px) | Laptop |
|---|---|
| <img src="docs/screenshots/mobile-details-or.png" width="260" alt="JanaSathi asking for the block, in Odia, on a phone"> | <img src="docs/screenshots/laptop-final-or.png" width="560" alt="Finished Odia complaint with PDF download and official submission channels on a laptop"> |

---

## Run it (one command)

```bash
git clone https://github.com/hk4crprasad/JanaSathi.git
cd JanaSathi
docker compose up --build
```

Open **http://localhost:3000**. No keys, no `.env` needed — without keys the app starts in **DEMO MODE**.

To use real speech and AI, create `.env` next to `docker-compose.yml` with your Sarvam key and restart:

```bash
echo "SARVAM_API_KEY=sk_your_key" > .env
docker compose up --build
```

> The microphone works on `http://localhost`. On any other host the browser requires **HTTPS** for mic access.

---

## Demo-mode walkthrough (no keys, no mic needed)

1. Open http://localhost:3000. A yellow **DEMO MODE** banner lists what is simulated. Pick a language at the top — **ଓଡ଼ିଆ · हिंदी · English** — or just say it; you can switch at any point without losing your answers.
2. Press **▶ Play Odia sample** repeatedly. Each press sends the next line of a scripted Odia water complaint:
   | You (sample) | JanaSathi |
   |---|---|
   | ଓଡ଼ିଆ | ଠିକ୍ ଅଛି, ଓଡ଼ିଆ। କଣ ହୋଇଛି? |
   | ଆମ ଗାଁରେ ପାଞ୍ଚ ଦିନ ହେଲା ପାଣି ଆସୁନି | ପାଣି ସମସ୍ୟା ଲେଖାଗଲା। କେଉଁ ଗାଁର କଥା? |
   | ଆମ ଗାଁର ନାଁ Kendupali | ଏହା କେଉଁ ବ୍ଲକରେ? |
   | Attabira block | *(reads back the complaint, asks for a yes)* |
   | ହଁ | *(complaint ready)* |
3. The district (Bargarh) is filled in from the block, and the duration (5 days) from the first sentence — nothing is asked twice.
4. On the final screen: **Download PDF**, **Copy text**, and the verified **Where to submit** list.
5. Try **▶ Play Hinglish sample** for an electricity complaint in Hindi/English mix.
6. Reload the page mid-conversation — the session is restored.

In demo mode the mic still records, but the mock speech recognizer returns the next scripted line instead of transcribing; the samples and the typing box are the honest way to test without keys. Replies are spoken with the browser's own voice.

### With a Sarvam key (real voice)

Tap the mic **once** and talk. Your words appear live while you speak, JanaSathi notices when you stop, answers in a natural Sarvam voice, and opens the mic again by itself for the next answer (**Hands-free**, can be switched off). Tap while it speaks to interrupt. Things to try:

- Correct yourself: *"change village"*, *"gaon badlo"*, *"ଗାଁ ବଦଳାଅ"*.
- Give an unclear number: *"panch ya nau din"* → *"Did you say 5 days or 9 days?"*
- Switch language mid-way: *"Hindi mein bolo"*, *"Odia re kuha"*, *"in English"*.
- Say *"repeat"* / *"ପୁଣି କୁହ"*, or *"cancel"* / *"ବାତିଲ"*.
- Stay silent → *"I didn't hear anything, please speak again."* Fail twice on the same question → a typing box appears (voice still works).

---

## What is live and what is simulated

| Part | With `SARVAM_API_KEY` | Without keys (demo mode) |
|---|---|---|
| Speech-to-text | **Live** – Sarvam `saaras:v4`, real-time WebSocket streaming (partial transcripts, server-side end-of-speech detection), `codemix` mode, Odisha place names as key terms. REST upload as fallback. | Simulated – scripted transcripts (mock) |
| Understanding | **Live** – Sarvam `sarvam-105b` chat completions, strict JSON validated with Pydantic, one retry | Rule-based extractor (keywords, number words in 3 languages, fuzzy match of 30 districts / 314 blocks) |
| Voice replies | **Live** – Sarvam `bulbul:v3`, streamed as PCM over WebSocket; REST MP3 as fallback | Browser `speechSynthesis` |
| Wispr Flow API | Optional, **not live** – stub behind the same STT interface, enabled only if `WISPR_API_KEY` is set and access is approved | – |
| PDF, submission routes, session restore | Same in both modes | Same in both modes |

The conversation logic (state machine, slot filling, confirmations) is identical in both modes; only the providers change. If a live provider fails, the app falls back (streaming → REST → typing box) without losing the conversation.

**JanaSathi never submits anything and never invents tracking numbers.** It prepares the complaint; the user submits it through one of the listed official channels.

---

## Architecture

```mermaid
flowchart LR
    subgraph Phone["Browser / PWA (React + Vite + Tailwind)"]
        Mic["Mic → AudioWorklet<br/>16 kHz PCM"]
        UI["Language bar · big mic · 5 steps<br/>typing box · samples · toasts"]
        Play["Gapless PCM player /<br/>speechSynthesis fallback"]
    end

    subgraph Front["frontend · nginx :3000"]
        Static["PWA files"]
        Proxy["/api · /ws proxy"]
    end

    subgraph Back["backend · FastAPI :8000"]
        WS["/ws/voice<br/>streaming turn"]
        REST["/api/turn · /api/session<br/>/api/complaint/{id}/pdf"]
        Engine["Flow engine<br/>WELCOME → LANGUAGE → ISSUE →<br/>DETAILS → REVIEW → FINAL"]
        Rules["Rule-based extractor<br/>+ odisha_places.json"]
        PDF["WeasyPrint PDF<br/>Noto Sans Oriya"]
        DB[("SQLite volume<br/>(Postgres via DATABASE_URL)")]
    end

    subgraph Sarvam["Sarvam AI"]
        STT["saaras:v4<br/>realtime STT"]
        LLM["sarvam-105b"]
        TTS["bulbul:v3<br/>streaming TTS"]
    end

    Mic -- "PCM frames" --> Proxy
    UI -- "text / samples" --> Proxy
    Proxy --> WS & REST
    WS --> STT
    WS & REST --> Engine
    Engine --> LLM
    Engine -. "no key / LLM down" .-> Rules
    WS --> TTS
    TTS -- "PCM chunks" --> Play
    Engine --> DB
    REST --> PDF
```

**Repository layout**

```
docker-compose.yml        frontend (nginx, port 3000) + backend (uvicorn, internal 8000) + SQLite volume
backend/app/
  main.py                 REST + WebSocket routes, rate limits, CORS
  flow/                   engine.py (state machine), rules.py, text.py (en/hi/or replies), places.py, samples.py
  stream/                 voice.py (/ws/voice), sarvam_ws.py (Sarvam realtime STT + streaming TTS)
  stt/  tts/  llm/        provider interfaces: sarvam, mock, wispr (stub)
  pdf/                    render.py + bundled Noto fonts (OFL)
  data/                   odisha_places.json (30 districts, 314 blocks), routes.json (verified channels)
backend/tests/            pytest: flow, corrections, cancel, language switch, providers, streaming, PDF, rate limits
backend/scripts/ws_e2e.py streams an audio file through /ws/voice and prints latencies
frontend/src/             App.tsx, useStreamingVoice.ts, useRecorder.ts, components/
```

**API**

| Endpoint | Purpose |
|---|---|
| `GET /healthz`, `GET /api/healthz` | Health check |
| `GET /api/config` | Which providers are live vs mock (drives the DEMO MODE banner) |
| `POST /api/session` · `GET /api/session/{id}` | Create / restore a conversation |
| `POST /api/turn` | One turn: `text`, `audio`, `silence` or `sample`, plus `session_id` |
| `WS /ws/voice?session_id=` | Real-time turn: PCM in, partial/final transcripts + turn + PCM reply out |
| `GET`/`POST /api/complaint/{id}/pdf` | Complaint PDF (Odia + English) |
| `POST /api/stt/token` | Reserved for Wispr client tokens (returns 501 until enabled) |

---

## Environment variables

All optional. Every variable has a safe default, so the app starts with none of them. See [`.env.example`](.env.example).

| Variable | Default | Meaning |
|---|---|---|
| `SARVAM_API_KEY` | *(empty)* | Enables Sarvam STT, LLM and TTS. Empty → demo mode |
| `STT_PROVIDER` / `TTS_PROVIDER` / `LLM_PROVIDER` | `auto` | `auto` uses Sarvam when the key is set, otherwise mock / rule-based. Set `mock` to force demo behaviour |
| `STREAMING_ENABLED` | `true` | Real-time voice over `/ws/voice`; the browser falls back to REST upload when off |
| `LLM_BASE_URL` | `https://api.sarvam.ai/v1` | Any OpenAI-compatible endpoint |
| `LLM_API_KEY` | *(empty)* | Key for a non-Sarvam LLM endpoint |
| `LLM_MODEL` | `sarvam-105b` | Chat model |
| `TTS_SPEAKER` | `priya` | Sarvam `bulbul:v3` voice |
| `WISPR_API_KEY` | *(empty)* | Reserved for the optional Wispr Flow API |
| `DATABASE_URL` | `sqlite:////data/janasathi.db` | SQLite in a Docker volume; any SQLAlchemy URL (e.g. Postgres) works |
| `CORS_ORIGINS` | `*` | Comma-separated allowed origins |
| `RATE_LIMIT_ENABLED` | `true` | Per-IP limits: 30 turns/min, 10 sessions/min, 20 PDFs/min |

---

## Privacy

- **No audio is stored.** Voice is streamed to the speech provider and discarded; only the text conversation state is kept.
- Logs contain no transcripts, replies or phone numbers — only states, error codes and timings.
- Name and phone are optional and only asked for if the user offers them.
- The API key stays on the server. The browser talks only to our backend, which relays audio to Sarvam.
- Data lives in a local SQLite file in a Docker volume (`docker compose down -v` deletes it). No accounts, no tracking, no third-party analytics.
- Nothing is sent to any government system. The user decides whether and where to submit.

---

## Tests

```bash
docker compose run --rm backend pytest -q
```

Covers the full Odia water complaint, a Hinglish complaint, correcting a wrong village, "5 or 9 days?" confirmation, cancel in Odia, language switch mid-flow, two failures → typing box, silence, Sarvam error mapping, the WebSocket voice turn, PDF generation (Odia font embedded, "not yet submitted" footer) and rate limits.

To measure real latency with a key (backend published or via the frontend proxy):

```bash
python backend/scripts/ws_e2e.py some-odia-speech.mp3 --base http://127.0.0.1:3000
```

---

## How it was built by voice with Wispr Flow

The project was built the way it asks villagers to work: **by speaking**. Every instruction to the AI coding assistant — the product spec, each build phase, bug reports, review comments — was dictated with **Wispr Flow** instead of typed, often in a mix of English and Hindi. Wispr Flow turned rambling spoken thoughts into clean, structured prompts, which made long specs (the state machine, error handling rules, Docker requirements) fast to produce and easy to iterate on.

The loop for each phase was: *speak the requirement → the assistant implements it → run the tests and the fresh-clone Docker check → speak the fixes.* Real Odia test audio was generated with Sarvam TTS and streamed back through the app to verify recognition, understanding and replies end to end.

---

## Submission channels (from `backend/app/data/routes.json`)

Only channels confirmed on an official page are listed, each with its source URL: **CPGRAMS** (pgportal.gov.in), **Odisha Jana Sunani**, **BASUDHA helpline 1916** and **PHEO** for drinking water, and the four Odisha electricity distribution companies (**TPCODL, TPSODL, TPWODL, TPNODL**, toll-free 1912).

## License & credits

Noto Sans and Noto Sans Oriya fonts © Google, SIL Open Font License (bundled in `backend/app/pdf/fonts/`). Speech and language AI by [Sarvam AI](https://www.sarvam.ai/).
