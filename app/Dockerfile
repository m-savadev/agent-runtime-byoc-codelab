# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080

WORKDIR /app

# Dependencies first, so code changes don't reinstall them (faster rebuilds).
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY weather_agent/ ./weather_agent/
COPY server.py main.py class_methods.json ./

# Run as an unprivileged user.
RUN useradd --create-home --uid 10001 agent
USER agent

# Agent Runtime sends traffic to 0.0.0.0:8080.
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
