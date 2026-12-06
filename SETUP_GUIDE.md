# SETUP GUIDE - read this first

## Step 1: Get the 3 free API keys
| Provider | Where | Env variable |
|---|---|---|
| Gemini | https://aistudio.google.com/apikey | `GEMINI_API_KEY` |
| Groq | https://console.groq.com/keys | `GROQ_API_KEY` |
| NVIDIA | https://build.nvidia.com (log in, pick any model, "Get API Key") | `NVIDIA_API_KEY` |

You can start with just one key. The server only uses providers that have a key.

## Step 2: Run locally
```bash
cd llm-service
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```
Open `.env` and paste your keys after the `=` signs (no quotes, no spaces).

Load the keys and start the server:
```bash
# Mac/Linux
export $(grep -v '^#' .env | xargs)
# Windows PowerShell (run once per terminal, with your real keys)
$env:GEMINI_API_KEY="..."; $env:GROQ_API_KEY="..."; $env:NVIDIA_API_KEY="..."

uvicorn main:app --reload
```
Open http://localhost:8000/docs and try `/chat` and `/extract`. Check http://localhost:8000/health to see which providers are configured.

Test fallback: put a wrong Gemini key in, call `/chat`. Response header `X-Provider` should say `groq`.

## Step 3: If a provider returns 404 / "model not found"
Model names get retired. Set the env variable instead of editing code:
`GEMINI_MODEL`, `GROQ_MODEL`, `NVIDIA_MODEL` (current names are listed on each provider's website).

## Step 4: Test Docker (required by the lab)
```bash
docker build -t llm-service .
docker run --rm -p 8000:8000 --env-file .env llm-service
```
Open http://localhost:8000/health. Keep the Dockerfile in the repo.

## Step 5: Push to GitHub
```bash
git init
git add .
git commit -m "M1: LLM service"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```
Before pushing, check `git status`: `.env` must NOT appear (the `.gitignore` blocks it).
Only `.env.example` (empty keys) goes to GitHub.

## Step 6: Deploy on Render (free)
1. Sign up at render.com with GitHub.
2. New -> Web Service -> pick your repo.
3. Instance type: **Free**. Runtime: **Python 3**.
4. Build command: `pip install -r requirements.txt`
5. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
6. Environment tab -> add: `GEMINI_API_KEY`, `GROQ_API_KEY`, `NVIDIA_API_KEY` (and optionally `PYTHON_VERSION` = `3.12.8`).
7. Deploy. Open `https://YOUR-APP.onrender.com/health` when it is live.
If Render asks for a credit card, message your instructor on Discord first.
Free service sleeps after 15 min; the first request then takes ~1 minute (normal).

## Step 7: Latency table for the README
```bash
python benchmark.py https://YOUR-APP.onrender.com 5
```
Paste the printed table into README.md (Latency section). Also replace `YOUR-APP` in the README with your real Render URL.

## Step 8 (Monday submission checklist)
- [ ] GitHub repo link, all code pushed
- [ ] Render URL (works, /health returns ok)
- [ ] README with latency table
- [ ] Bonus only: Vercel URL

## Bonus: Vercel chat page
On Render set `ALLOWED_ORIGINS=https://your-app.vercel.app` (only your URL, no trailing slash). Put the Render URL in a Vercel env variable. Never put API keys in the page.

## Quick troubleshooting
| Problem | Fix |
|---|---|
| `503 No API keys configured` | Keys missing: check `/health`, re-export env variables or add them on Render |
| `400 Provider ... has no API key` | You forced a provider whose key is not set |
| `503 all providers failed` | Read `details` in the response: usually wrong key, 429 limit or wrong model name |
| Render build fails | Check the build command and that `requirements.txt` is in the repo root |
| Browser CORS error | `ALLOWED_ORIGINS` must exactly match your Vercel URL |
