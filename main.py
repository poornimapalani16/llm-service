"""Lab 1 (M1): LLM service with fallback router, cache, streaming /chat and /extract."""
# =============================================================================
# QUICK GUIDE (full steps are in SETUP_GUIDE.md)
#
# RUN LOCALLY:
#   pip install -r requirements.txt
#   cp .env.example .env        -> open .env and paste your 3 API keys
#   export $(grep -v '^#' .env | xargs)       (Windows PowerShell: see SETUP_GUIDE.md)
#   uvicorn main:app --reload   -> open http://localhost:8000/docs
#
# DEPLOY ON RENDER (free):
#   Build command: pip install -r requirements.txt
#   Start command: uvicorn main:app --host 0.0.0.0 --port $PORT
#   Add GEMINI_API_KEY, GROQ_API_KEY, NVIDIA_API_KEY under Environment.
#   NEVER write keys inside this file.
#
# WHAT YOU MAY NEED TO CHANGE:
#   1. Model names below (only if a provider returns 404 "model not found").
#      Easiest: set GEMINI_MODEL / GROQ_MODEL / NVIDIA_MODEL env variables.
#   2. ALLOWED_ORIGINS env variable (only for the Vercel bonus).
#   3. Fallback order: reorder the PROVIDERS list below.
# =============================================================================
import asyncio
import hashlib
import json
import logging
import os
import re
import time
from datetime import date
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ValidationError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("llm-service")

# ---------------------------------------------------------------- providers
# FALLBACK ORDER = order of this list (first = tried first).
# Keys are read from environment variables, never hard-coded.
# All three expose OpenAI-compatible chat endpoints, so one code path serves all.
PROVIDERS = [
    {
        "name": "gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "key_env": "GEMINI_API_KEY",
        "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),  # CHANGE if 404
    },
    {
        "name": "groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),  # CHANGE if 404
    },
    {
        "name": "nvidia",
        "url": "https://integrate.api.nvidia.com/v1/chat/completions",
        "key_env": "NVIDIA_API_KEY",
        "model": os.getenv("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct"),  # CHANGE if 404
    },
]
BY_NAME = {p["name"]: p for p in PROVIDERS}

TIMEOUT = httpx.Timeout(connect=5.0, read=30.0, write=10.0, pool=5.0)
FIRST_TOKEN_TIMEOUT = 15.0   # if no first token in this time, try next provider
COOLDOWN_SECONDS = 60        # skip a failed provider for this long
RATE_LIMIT_COOLDOWN = 120    # longer pause after HTTP 429 (daily/minute limit)
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
CACHE_MAX = 500

_cooldown: dict[str, float] = {}
_cache: dict[str, dict] = {}


class ProviderError(Exception):
    pass


class AllProvidersFailed(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors))


def _api_key(p) -> Optional[str]:
    return os.getenv(p["key_env"])


def _candidates(forced: Optional[str]):
    """Providers to try, in order. A forced provider disables fallback (used for benchmarking)."""
    if forced:
        p = BY_NAME.get(forced)
        if not p or not _api_key(p):
            raise HTTPException(400, f"Provider '{forced}' unknown or has no API key set")
        return [p]
    with_keys = [p for p in PROVIDERS if _api_key(p)]
    if not with_keys:
        raise HTTPException(503, "No API keys configured on the server")
    now = time.time()
    healthy = [p for p in with_keys if _cooldown.get(p["name"], 0) <= now]
    return healthy or with_keys  # if all are cooling down, try them all anyway


def _mark_failed(p, err: Exception):
    seconds = RATE_LIMIT_COOLDOWN if "429" in str(err) else COOLDOWN_SECONDS
    _cooldown[p["name"]] = time.time() + seconds
    log.warning("provider=%s failed (%s); cooling down %ss", p["name"], err, seconds)


def _payload(p, messages, stream, temperature=0.3, max_tokens=1024):
    return {
        "model": p["model"],
        "messages": messages,
        "stream": stream,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def _headers(p):
    return {"Authorization": f"Bearer {_api_key(p)}", "Content-Type": "application/json"}


# ---------------------------------------------------------------- cache
def _cache_key(endpoint: str, text: str, extra: str = "") -> str:
    norm = re.sub(r"\s+", " ", text.strip().lower())
    return hashlib.sha256(f"{endpoint}|{extra}|{norm}".encode()).hexdigest()


def _cache_get(key: str):
    item = _cache.get(key)
    if not item:
        return None
    if time.time() - item["t"] > CACHE_TTL:
        _cache.pop(key, None)
        return None
    return item


def _cache_set(key: str, value: dict):
    if len(_cache) >= CACHE_MAX:  # drop the oldest entry
        _cache.pop(min(_cache, key=lambda k: _cache[k]["t"]), None)
    _cache[key] = {**value, "t": time.time()}


# ---------------------------------------------------------------- non-streaming call
async def _call_once(p, messages, temperature=0.0, max_tokens=512) -> str:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            r = await client.post(
                p["url"], headers=_headers(p), json=_payload(p, messages, False, temperature, max_tokens)
            )
        except httpx.HTTPError as e:
            raise ProviderError(f"network error: {type(e).__name__}") from e
    if r.status_code != 200:
        raise ProviderError(f"HTTP {r.status_code}: {r.text[:150]}")
    try:
        text = r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        raise ProviderError("bad response shape") from e
    if not text:
        raise ProviderError("empty response")
    return text


# ---------------------------------------------------------------- streaming call
async def _tokens(lines):
    async for line in lines:
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            return
        try:
            delta = json.loads(data)["choices"][0]["delta"].get("content")
        except Exception:
            continue
        if delta:
            yield delta


async def _open_stream(messages, forced):
    """Try providers until one yields a first token. Fallback is only possible before that."""
    errors = []
    for p in _candidates(forced):
        client = httpx.AsyncClient(timeout=TIMEOUT)
        resp = None
        try:
            req = client.build_request("POST", p["url"], headers=_headers(p), json=_payload(p, messages, True))
            resp = await client.send(req, stream=True)
            if resp.status_code != 200:
                body = (await resp.aread())[:150].decode(errors="ignore")
                raise ProviderError(f"HTTP {resp.status_code}: {body}")
            gen = _tokens(resp.aiter_lines())
            try:
                first = await asyncio.wait_for(anext(gen), FIRST_TOKEN_TIMEOUT)
            except (StopAsyncIteration, asyncio.TimeoutError) as e:
                raise ProviderError(f"no first token ({type(e).__name__})") from e
            return p["name"], first, gen, resp, client
        except Exception as e:  # any failure -> next provider
            err = e if isinstance(e, ProviderError) else ProviderError(f"{type(e).__name__}: {e}")
            _mark_failed(p, err)
            errors.append(f"{p['name']}: {err}")
            if resp is not None:
                await resp.aclose()
            await client.aclose()
    raise AllProvidersFailed(errors)


# ---------------------------------------------------------------- app
app = FastAPI(title="LLM Service (M1)")

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if origins:  # only your Vercel URL(s); empty = no cross-site access
    app.add_middleware(
        CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"],
        expose_headers=["X-Provider", "X-Cache"],
    )


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    system: Optional[str] = Field(default=None, max_length=1000)
    provider: Optional[str] = Field(default=None, description="Force one provider (no fallback)")
    use_cache: bool = True


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    provider: Optional[str] = None
    use_cache: bool = True


class Extraction(BaseModel):
    name: Optional[str] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    date: Optional[str] = None  # ISO YYYY-MM-DD


@app.get("/")
def root():
    return {"service": "llm-service", "endpoints": ["/health", "/chat", "/extract", "/docs"]}


@app.get("/health")
def health():
    now = time.time()
    return {
        "status": "ok",
        "providers": {
            p["name"]: {
                "configured": bool(_api_key(p)),
                "model": p["model"],
                "cooling_down": _cooldown.get(p["name"], 0) > now,
            }
            for p in PROVIDERS
        },
        "cache_entries": len(_cache),
    }


@app.post("/chat")
async def chat(req: ChatRequest):
    key = _cache_key("chat", req.message, req.system or "")
    if req.use_cache and not req.provider:
        hit = _cache_get(key)
        if hit:
            async def replay():
                text = hit["text"]
                for i in range(0, len(text), 24):
                    yield text[i:i + 24]
                    await asyncio.sleep(0)
            return StreamingResponse(
                replay(), media_type="text/plain; charset=utf-8",
                headers={"X-Provider": hit["provider"], "X-Cache": "HIT"},
            )

    messages = []
    if req.system:
        messages.append({"role": "system", "content": req.system})
    messages.append({"role": "user", "content": req.message})

    try:
        provider, first, gen, resp, client = await _open_stream(messages, req.provider)
    except AllProvidersFailed as e:
        raise HTTPException(503, {"error": "all providers failed", "details": e.errors})

    async def body():
        parts = [first]
        complete = False
        try:
            yield first
            async for t in gen:
                parts.append(t)
                yield t
            complete = True
        except Exception as e:
            log.warning("stream interrupted (%s): %s", provider, e)
            yield "\n\n[stream interrupted]"
        finally:
            await resp.aclose()
            await client.aclose()
            if complete and not req.provider:
                _cache_set(key, {"text": "".join(parts), "provider": provider})

    return StreamingResponse(
        body(), media_type="text/plain; charset=utf-8",
        headers={"X-Provider": provider, "X-Cache": "MISS"},
    )


EXTRACT_SYSTEM = (
    "You extract structured data from messy text. Today's date is {today}. "
    "Reply with ONLY a JSON object, no markdown, with keys: "
    '"name" (person name or null), "amount" (number or null), '
    '"currency" (ISO code like INR, or null), "date" (YYYY-MM-DD or null; '
    "if the year is missing use the current year). Use null for anything not in the text. "
    '"rupees" or "Rs" means INR.'
)


def _parse_json(text: str) -> Extraction:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ProviderError("no JSON found in output")
    try:
        return Extraction(**json.loads(m.group(0)))
    except (json.JSONDecodeError, ValidationError, TypeError) as e:
        raise ProviderError(f"invalid JSON: {type(e).__name__}") from e


@app.post("/extract")
async def extract(req: ExtractRequest):
    key = _cache_key("extract", req.text)
    if req.use_cache and not req.provider:
        hit = _cache_get(key)
        if hit:
            return {"data": hit["data"], "provider": hit["provider"], "cached": True, "latency_s": 0.0}

    messages = [
        {"role": "system", "content": EXTRACT_SYSTEM.format(today=date.today().isoformat())},
        {"role": "user", "content": req.text},
    ]
    errors = []
    start = time.perf_counter()
    for p in _candidates(req.provider):
        try:
            data = _parse_json(await _call_once(p, messages)).model_dump()
        except ProviderError as e:
            _mark_failed(p, e)
            errors.append(f"{p['name']}: {e}")
            continue
        latency = round(time.perf_counter() - start, 2)
        if not req.provider:
            _cache_set(key, {"data": data, "provider": p["name"]})
        return {"data": data, "provider": p["name"], "cached": False, "latency_s": latency}
    raise HTTPException(503, {"error": "all providers failed", "details": errors})
