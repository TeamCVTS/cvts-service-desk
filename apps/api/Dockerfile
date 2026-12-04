# CVTS Service Desk API - portable container (works on Render, Cloud Run, etc.)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
RUN pip install . "opentelemetry-api>=1.44,<1.46"   COPY scripts ./scripts


RUN useradd --create-home appuser
USER appuser

# Hosts like Render inject $PORT; fall back to 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
