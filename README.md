# LLM Service (Lab 1 / M1)

FastAPI backend that sits in front of free LLM APIs. If one provider fails, it falls back to the next.

**Live URL:** https://llm-service-chat-ui.vercel.app/  (first request after sleep takes ~1 min)

## Endpoints
| Endpoint | What it does |
|---|---|
| `POST /chat` | `{"message": "..."}` -> answer streamed word by word (plain text). Headers `X-Provider`, `X-Cache` show who answered. |
| `POST /extract` | `{"text": "Rahul paid 500 rupees on 3 Dec"}` -> `{"data": {"name","amount","currency","date"}, "provider", "cached", "latency_s"}` |
| `GET /health` | Provider config status, cooldowns, cache size |
| `GET /docs` | Interactive API docs |

## How fallback works
1. Order is **Gemini -> Groq -> NVIDIA** (only providers with an API key are used).
2. A provider fails on: network error, non-200 status (e.g. 429 limit), empty answer, or no first token within 15 s.
3. A failed provider is skipped for 60 s (120 s after a 429), so users don't wait on a dead model again and again.
4. For `/chat`, fallback happens before the first word is sent. After streaming starts, a failure ends the stream with `[stream interrupted]`.
5. For `/extract`, invalid JSON from a model also counts as a failure and the next model is tried.
6. If all fail: HTTP 503 with the reason from each provider.

## Cache
Same question (case and spaces ignored) -> saved answer, no model call, no quota. In memory, 1 hour TTL, max 500 entries. It resets when the server restarts or sleeps.

## Run locally
```bash
pip install -r requirements.txt
cp .env.example .env   # add your keys
export $(grep -v '^#' .env | xargs)
uvicorn main:app --reload
```
Test:
```bash
curl -N -X POST localhost:8000/chat -H "Content-Type: application/json" -d '{"message":"Hi!"}'
curl -X POST localhost:8000/extract -H "Content-Type: application/json" -d '{"text":"Rahul paid 500 rupees on 3 Dec"}'
```

## Docker
```bash
docker build -t llm-service .
docker run --rm -p 8000:8000 --env-file .env llm-service
```

## Latency (seconds per answer)
Generated with `python benchmark.py https://YOUR-APP.onrender.com 5` (full answer time, cache off).

| Model | Avg (s) | Min (s) | Max (s) | Failures |
|---|---|---|---|---|
| gemini | 3.80 | 2.32 | 6.38 | 0/5 |
| groq | 1.57 | 1.13 | 1.87 | 0/5 |
| nvidia | 13.93 | 1.83 | 32.80 | 0/5 |
