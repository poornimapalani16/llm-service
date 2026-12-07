<div align="center">

# LLM Service

**A resilient multi-provider LLM gateway with automatic failover, streaming, and intelligent response caching.**

*One API. Multiple LLM providers. Built-in resilience.*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Gemini](https://img.shields.io/badge/LLM-Gemini-8E75B2)
![Groq](https://img.shields.io/badge/LLM-Groq-F55036)
![NVIDIA](https://img.shields.io/badge/LLM-NVIDIA-76B900)
![Render](https://img.shields.io/badge/Backend-Render-46E3B7?logo=render&logoColor=black)
![Vercel](https://img.shields.io/badge/Frontend-Vercel-000000?logo=vercel&logoColor=white)

[**Live Chat Demo**](https://llm-service-chat-ui.vercel.app/) · [**API Documentation**](https://llm-service-bfq5.onrender.com/docs) · [**Health Check**](https://llm-service-bfq5.onrender.com/health)

</div>

---

## Overview

LLM applications often depend on a single model provider. When that provider experiences rate limits, network failures, service interruptions, or quota exhaustion, the application can become unavailable.

**LLM Service** addresses this problem by introducing a resilient backend layer between applications and multiple LLM providers.

Instead of connecting directly to individual models, clients interact with a unified FastAPI service. The backend attempts to generate a response using Gemini first, automatically switches to Groq if Gemini fails, and then attempts NVIDIA as the final fallback.

The service also includes response caching, provider cooldowns, streaming generation, structured information extraction, and centralized configuration.

The goal is to demonstrate practical AI engineering patterns for building more reliable applications on top of free-tier LLM infrastructure.

Originally developed as part of **C3 Labs – AI Engineering, Lab 1 (Milestone M1)**, this project serves as a reusable backend foundation for future AI applications, including RAG systems and AI-powered agents.

## Live Deployment

| Component | Link |
|---|---|
| Backend API | https://llm-service-bfq5.onrender.com |
| Interactive API Documentation | https://llm-service-bfq5.onrender.com/docs |
| Health Check | https://llm-service-bfq5.onrender.com/health |
| Streaming Chat UI | https://llm-service-chat-ui.vercel.app/ |

> **Deployment Note:** The backend is hosted on Render's free tier. The service may sleep after 15 minutes of inactivity. The first request after sleeping may take approximately one minute while the server starts. This is a hosting limitation rather than an application-level failure.

## Key Features

| Feature | Description |
|---|---|
| **Multi-Provider LLM Gateway** | Integrates Gemini, Groq, and NVIDIA through a unified API |
| **Automatic Failover** | Switches to another provider when the current provider fails |
| **Streaming Chat** | Streams generated responses over HTTP as they arrive |
| **Structured Extraction** | Converts unstructured text into validated JSON |
| **Provider Cooldown** | Temporarily skips providers that recently failed |
| **Response Caching** | Reuses previous responses to reduce latency and API usage |
| **Provider Selection** | Supports individual provider testing and benchmarking |
| **Health Monitoring** | Exposes provider configuration, cooldown status, and cache information |
| **Docker Support** | Packages the backend into a portable container |
| **Cloud Deployment** | Deployed backend on Render and frontend on Vercel |
| **Secure Configuration** | Keeps API keys on the backend using environment variables |
| **Request Validation** | Uses Pydantic for validating incoming API requests |

## Architecture

```mermaid
flowchart TD
    A[Chat UI - Vercel] --> B[FastAPI - Render]
    C[External HTTP Client] --> B

    B --> D{Cache Hit?}

    D -->|Yes| E[Return Cached Response]
    D -->|No| F[Fallback Router]

    F --> G[Gemini]
    G -->|Failure| H[Groq]
    H -->|Failure| I[NVIDIA]

    G -->|Success| J[Response]
    H -->|Success| J
    I -->|Success| J

    J --> K[Cache Response]
    K --> L[Return to Client]

    E --> L
```

### Request Lifecycle

1. The client submits a request to the FastAPI backend.
2. The request is validated using Pydantic.
3. The backend checks whether a matching response exists in the cache.
4. If a cached response is available, it is returned immediately.
5. Otherwise, the fallback router selects the first eligible provider.
6. The backend attempts generation using the configured provider.
7. If generation fails, the provider is temporarily placed into cooldown and the next provider is attempted.
8. The successful response is returned to the client and stored in the cache when applicable.
9. If all providers fail, the service returns an HTTP 503 error with failure details.

## Tech Stack

| Category | Technology |
|---|---|
| Programming Language | Python 3.12 |
| Backend Framework | FastAPI |
| ASGI Server | Uvicorn |
| HTTP Client | httpx |
| Request Validation | Pydantic v2 |
| LLM Providers | Google Gemini, Groq, NVIDIA |
| API Communication | OpenAI-compatible chat completion endpoints |
| Containerization | Docker |
| Backend Hosting | Render |
| Frontend Hosting | Vercel |
| Frontend | HTML, CSS, JavaScript |

## API Reference

### 1. Streaming Chat

`POST /chat`

Generates a response to a user message and streams the output as plain text.

**Request**

```json
{
  "message": "Explain what an API is in two sentences."
}
```

**Example using curl**

```bash
curl -N -X POST https://llm-service-bfq5.onrender.com/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain what an API is in two sentences."}'
```

**Request Parameters**

| Parameter | Type | Required | Description |
|---|---|---|---|
| `message` | string | Yes | User input, 1–4000 characters |
| `system` | string | No | Optional system prompt |
| `provider` | string | No | Force a specific provider: `gemini`, `groq`, or `nvidia` |
| `use_cache` | boolean | No | Enables response caching; defaults to `true` |

**Response Behavior**

- Streams the generated response as plain text.
- Uses automatic fallback when no provider is explicitly forced.
- Returns provider and cache information through response headers.

| Header | Description |
|---|---|
| `X-Provider` | Provider that generated the response |
| `X-Cache` | Whether the response was a cache hit or miss |

> When a specific provider is forced, automatic fallback is disabled. This behavior is useful for model benchmarking and provider-specific testing.

### 2. Structured Data Extraction

`POST /extract`

Extracts structured information from unstructured text and validates the result.

**Request**

```json
{
  "text": "Rahul paid 500 rupees on 3 Dec"
}
```

**Example Response**

```json
{
  "data": {
    "name": "Rahul",
    "amount": 500.0,
    "currency": "INR",
    "date": "2026-12-03"
  },
  "provider": "gemini",
  "cached": false,
  "latency_s": 1.42
}
```

> The response values depend on the input and model output. The example illustrates the expected structure.

**Capabilities**

- Extracts predefined fields from natural language.
- Uses schema validation for structured output.
- Treats invalid JSON as a provider failure.
- Supports automatic provider fallback.
- Returns provider information and request latency.

### 3. Health Check

`GET /health`

Provides information about the backend and configured providers.

The endpoint reports:

- Server status
- Configured provider information
- Provider model names
- Provider cooldown status
- Number of cached entries

**Live Endpoint:** https://llm-service-bfq5.onrender.com/health

### Error Handling

| HTTP Status | Meaning |
|---|---|
| `400` | Unknown provider or forced provider without an API key |
| `422` | Invalid request body or validation failure |
| `503` | All providers failed, or no API keys are configured |

The backend handles provider errors and exposes failure details when generation cannot be completed.

## Fallback Router & Reliability

The fallback router is the core reliability component of the service.

### Provider Priority

The backend attempts providers in the following order:

1. Google Gemini
2. Groq
3. NVIDIA

Only providers with configured API keys are eligible for use.

### Failure Detection

A provider is considered unsuccessful when any of the following occurs:

- Network or connection error
- Non-successful HTTP response, such as HTTP 429
- Empty model response
- No first token received within 15 seconds
- Invalid JSON during structured extraction

### Cooldown Mechanism

When a provider fails, it is temporarily skipped to avoid repeated requests to an unhealthy or rate-limited service.

| Failure | Cooldown |
|---|---|
| General failure | 60 seconds |
| HTTP 429 rate limit | 120 seconds |

After the cooldown period, the provider becomes eligible again.

### Resilience Behavior

- Providers are attempted sequentially according to priority.
- Failed providers are temporarily skipped.
- If all providers are cooling down, the router attempts them anyway instead of immediately refusing the request.
- If every provider fails, the backend returns HTTP 503 with failure details.

### Streaming Failover

For `/chat`, fallback is attempted before the first token is sent to the client.

Once streaming begins, switching providers is not supported because part of the response has already been delivered.

If the stream fails after it has started, the response ends with:

```text
[stream interrupted]
```

This limitation is documented to make the streaming failure behavior predictable.

## Response Caching

The service includes an in-memory response cache to reduce unnecessary model calls.

### Cache Configuration

| Property | Value |
|---|---|
| Storage | In-memory |
| Default TTL | 3600 seconds |
| Maximum Entries | 500 |
| Eviction | Oldest entry removed first |
| Cache Key | Hash of endpoint and message |
| Persistence | None |

### Cache Behavior

- Repeated questions can return previously generated responses.
- Cache hits avoid additional LLM provider requests.
- Cached responses are returned with cache status information.
- Streaming responses are stored after the stream completes.
- Cached streaming responses are replayed in chunks.
- Forced-provider benchmark requests bypass the cache.
- Cache entries expire after the configured TTL.
- The cache resets when the server restarts or sleeps.

### Benefits

- Reduces repeated API usage.
- Improves response time for repeated requests.
- Helps conserve free-tier provider quotas.
- Reduces unnecessary network calls.

> The current implementation uses an in-memory cache for simplicity. Persistent caching can be introduced in a future version using Redis or SQLite.

## Testing & Benchmarking

The project includes a benchmark script for evaluating individual provider performance.

### Benchmark Command

```bash
python benchmark.py https://llm-service-bfq5.onrender.com 5
```

The benchmark tests each provider individually with fallback disabled and caching turned off to measure its own performance.

### Metrics

| Metric | Description |
|---|---|
| Average Latency | Mean time to generate a complete response |
| Minimum Latency | Fastest observed response |
| Maximum Latency | Slowest observed response |
| Failures | Number of unsuccessful requests |

### Benchmark Results

All times are the full answer time in seconds (5 requests per provider, fallback and cache disabled).

| Provider | Average (s) | Minimum (s) | Maximum (s) | Failures |
|---|---|---|---|---|
| Gemini | 3.80 | 2.32 | 6.38 | 0/5 |
| Groq | 1.57 | 1.13 | 1.87 | 0/5 |
| NVIDIA | 13.93 | 1.83 | 32.80 | 0/5 |

**Observations**

- **Groq is the fastest and most consistent.** Its average is 1.57 s and its slowest request was only 1.87 s.
- **Gemini is stable and moderately fast.** It averages 3.80 s, with a worst case of 6.38 s.
- **NVIDIA is the slowest and the least predictable.** Its average of 13.93 s hides a wide range, from 1.83 s to 32.80 s. This is why it works well as the last fallback rather than the primary provider.
- **All 15 benchmark requests succeeded.** There were no failures in this run.
- **The provider order is configurable.** To prioritise speed, move Groq to the top of the `PROVIDERS` list in `main.py`.

### Measurement Conditions

- Benchmark script: `benchmark.py`
- Requests per provider: 5
- Server: Render deployment (free tier, awake before testing)
- Cache: Disabled for benchmark requests
- Provider fallback: Disabled for individual provider testing
- Measured: December 2026

> Model latency varies depending on provider load, network conditions, rate limits, and hosting conditions. Render cold-start time should be measured separately from model generation latency.

## Project Structure

```text
llm-service/
│
├── main.py                # FastAPI application, API routes, fallback router, and cache
├── benchmark.py           # Provider latency benchmarking
├── requirements.txt       # Python dependencies
├── Dockerfile             # Container configuration
├── .env.example           # Environment variable template
├── .dockerignore          # Docker build exclusions
├── .gitignore             # Git exclusions
├── .python-version        # Python version configuration
│
└── chat-ui/
    ├── public/
    │   ├── index.html
    │   └── config.js
    ├── build.js
    ├── package.json
    └── vercel.json
```

## Getting Started

Run the backend locally to explore the API and test different providers.

### Prerequisites

- Python 3.12
- Git
- At least one LLM provider API key

API key sources:

- [Google AI Studio](https://aistudio.google.com/apikey)
- [Groq Console](https://console.groq.com/keys)
- [NVIDIA Build](https://build.nvidia.com)

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd llm-service
```

Replace `<your-repo-url>` with the actual repository URL.

### 2. Create a Virtual Environment

**Windows**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS**

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the environment template.

**Windows**

```bash
copy .env.example .env
```

**Linux / macOS**

```bash
cp .env.example .env
```

Add your API keys to `.env`.

Example:

```env
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key
NVIDIA_API_KEY=your_nvidia_api_key

ALLOWED_ORIGINS=http://localhost:3000

GEMINI_MODEL=gemini-2.5-flash
GROQ_MODEL=llama-3.3-70b-versatile
NVIDIA_MODEL=meta/llama-3.3-70b-instruct

CACHE_TTL_SECONDS=3600
```

> Use actual model names supported by your provider accounts. Model availability and free-tier limits may change.

### 5. Start the Backend

```bash
uvicorn main:app --reload
```

The backend will be available at http://localhost:8000.

### 6. Explore the API

Open the interactive documentation at http://localhost:8000/docs.

Use Swagger UI to test the endpoints and inspect their request and response behavior.

## Docker

The backend can be packaged into a Docker container for local execution and cloud deployment.

### Build the Image

```bash
docker build -t llm-service .
```

### Run the Container

```bash
docker run --rm -p 8000:8000 --env-file .env llm-service
```

The container reads the `PORT` environment variable, defaulting to 8000.

This allows the same container configuration to be used locally and on Render.

## Deployment

### Backend – Render

The FastAPI backend is deployed on Render.

| Setting | Value |
|---|---|
| Runtime | Python |
| Instance Type | Free |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn main:app --host 0.0.0.0 --port $PORT` |

Configure the following environment variables in the Render dashboard:

- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `NVIDIA_API_KEY`
- `ALLOWED_ORIGINS`
- `GEMINI_MODEL`
- `GROQ_MODEL`
- `NVIDIA_MODEL`
- `CACHE_TTL_SECONDS`

API keys should remain in the server environment and must never be committed to the repository.

### Frontend – Vercel

The chat interface is deployed on Vercel.

Deployment configuration:

1. Import the GitHub repository into Vercel.
2. Set the Root Directory to `chat-ui`.
3. Select the `Other` framework preset.
4. Configure `API_URL` with the deployed Render backend URL.
5. Ensure the build script generates `config.js` using the configured API URL.
6. Redeploy the frontend.

The frontend communicates with the backend using the deployed API endpoint.

### CORS Configuration

The backend uses an explicit allowed-origin configuration.

Set `ALLOWED_ORIGINS` to the exact frontend URL that should be permitted to access the API.

An empty value disables cross-origin access.

## Configuration

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | At least one provider key required | Google Gemini API key |
| `GROQ_API_KEY` | At least one provider key required | Groq API key |
| `NVIDIA_API_KEY` | At least one provider key required | NVIDIA API key |
| `ALLOWED_ORIGINS` | Optional | Comma-separated allowed frontend origins |
| `GEMINI_MODEL` | Optional | Gemini model override |
| `GROQ_MODEL` | Optional | Groq model override |
| `NVIDIA_MODEL` | Optional | NVIDIA model override |
| `CACHE_TTL_SECONDS` | Optional | Cache lifetime in seconds |
| `API_URL` | Frontend deployment | Backend URL used by the chat UI |

### Default Models

| Provider | Model |
|---|---|
| Gemini | `gemini-2.5-flash` |
| Groq | `llama-3.3-70b-versatile` |
| NVIDIA | `meta/llama-3.3-70b-instruct` |

Model names can be overridden through environment variables to accommodate provider changes or model retirement.

## Design Decisions

### 1. Unified API Instead of Provider-Specific SDKs

All three providers expose OpenAI-compatible chat endpoints.

A shared client implementation reduces dependencies and keeps request handling, streaming, and error handling consistent across providers.

### 2. Automatic Failover Instead of Single-Provider Dependency

A single model provider can become a point of failure.

The fallback router improves availability by attempting alternative providers when the primary provider is unavailable or unsuccessful.

### 3. Cooldown Instead of Repeated Blind Retries

Repeated requests to a rate-limited provider waste time and API quota.

Cooldowns temporarily skip failing providers and allow the service to continue using alternatives.

### 4. In-Memory Cache for Simplicity

A lightweight cache provides fast response reuse without requiring a separate database service.

This is suitable for the current deployment but can be replaced with persistent storage as the application evolves.

### 5. Streaming for Better User Experience

Streaming allows clients to receive generated text progressively instead of waiting for the complete response.

The backend performs fallback before streaming starts to avoid switching providers after partial output has already been delivered.

### 6. Environment-Based Secret Management

Provider API keys are stored on the backend through environment variables.

The frontend communicates with the backend and does not directly access provider credentials.

### 7. Explicit CORS Configuration

The service allows cross-origin access only from configured origins.

This prevents the backend from unintentionally accepting browser requests from arbitrary websites.

## Limitations

- Render free-tier hosting may introduce cold-start latency.
- Provider free-tier quotas and availability may change.
- The cache is in-memory and is lost when the server restarts or sleeps.
- The current chat endpoint is single-turn and does not retain conversation history.
- The service does not support persistent user sessions.
- If a stream fails after generation begins, automatic provider switching is not possible.
- API authentication and per-user rate limiting are not currently implemented.
- The fallback router improves resilience but cannot guarantee continuous availability if all providers or the hosting service fail.

## Future Improvements

- [ ] Multi-turn conversation support
- [ ] Persistent caching with Redis or SQLite
- [ ] Per-provider latency and reliability metrics
- [ ] Request logging and observability
- [ ] API-key authentication
- [ ] Rate limiting and usage tracking
- [ ] Retry policies with configurable backoff
- [ ] Embedding generation endpoint
- [ ] RAG integration endpoints
- [ ] Improved streaming recovery and error reporting

## Author

**Poornima P**

Computer Science Engineering Student | AI Engineering | Generative AI | Agentic AI

- [GitHub](https://github.com/poornimapalani16)
- [LinkedIn](https://linkedin.com/in/poornima-p-180527340/)
- [Portfolio](https://poornimapalani16.github.io/portfolio/)

---

Built as part of **C3 Labs – AI Engineering, Lab 1 (Milestone M1)**.

*Exploring reliable AI systems, LLM infrastructure, RAG applications, and AI-powered backend engineering.*
