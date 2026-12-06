"""Measure seconds per provider and print a markdown table for the README.
Usage: python benchmark.py [BASE_URL] [RUNS]
Example: python benchmark.py https://your-app.onrender.com 5
"""
import statistics
import sys
import time

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
RUNS = int(sys.argv[2]) if len(sys.argv) > 2 else 5
PROMPTS = [
    "Explain what an API is in two sentences.",
    "What is the capital of France?",
    "Give me three tips for learning Python.",
    "What does HTTP status 404 mean?",
    "Define machine learning in one sentence.",
    "What is a Docker container?",
    "Explain recursion simply.",
    "What is JSON?",
    "Name two uses of a cache.",
    "What is FastAPI?",
]

print("Waking server...", httpx.get(f"{BASE}/health", timeout=90).status_code)
rows = []
for provider in ["gemini", "groq", "nvidia"]:
    times, fails = [], 0
    for i in range(RUNS):
        t = time.perf_counter()
        try:
            r = httpx.post(
                f"{BASE}/chat",
                json={"message": PROMPTS[i % len(PROMPTS)], "provider": provider, "use_cache": False},
                timeout=60,
            )
            if r.status_code == 200 and r.text.strip():
                times.append(time.perf_counter() - t)
            else:
                fails += 1
        except httpx.HTTPError:
            fails += 1
    if times:
        rows.append((provider, statistics.mean(times), min(times), max(times), fails))
    else:
        rows.append((provider, None, None, None, fails))

print("\n| Model | Avg (s) | Min (s) | Max (s) | Failures |")
print("|---|---|---|---|---|")
for name, avg, lo, hi, f in rows:
    if avg is None:
        print(f"| {name} | - | - | - | {f}/{RUNS} |")
    else:
        print(f"| {name} | {avg:.2f} | {lo:.2f} | {hi:.2f} | {f}/{RUNS} |")
