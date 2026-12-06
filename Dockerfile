# Docker: build -> docker build -t llm-service .
# Docker: run   -> docker run --rm -p 8000:8000 --env-file .env llm-service
# (.env must exist locally with your keys; it is NOT copied into the image.)
# Render passes $PORT automatically; locally it falls back to 8000.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

# Render sets $PORT; default to 8000 locally
EXPOSE 8000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
