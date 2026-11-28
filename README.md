# JanaSathi AI – Your Voice, Your Rights

Voice-first civic complaint assistant for rural Odisha (Odia / Hindi / English).

## Run
```bash
docker compose up --build
```
Open http://localhost:3000. No keys needed: without keys the app runs in **DEMO MODE**.

To use real speech + AI, copy `.env.example` to `.env`, set `SARVAM_API_KEY`, and run `docker compose up --build` again.
Compose reads `.env` from the repo root automatically.
