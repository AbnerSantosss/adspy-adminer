# Dois alvos: "api" (leve) e "worker" (Playwright + ffmpeg).
# O código-fonte vem de ./backend montado em /app (veja docker-compose.yml);
# o COPY abaixo serve para a imagem funcionar sozinha, sem o bind mount.

# ---------- API ----------
FROM python:3.12-slim AS api
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app
WORKDIR /app
COPY pyproject.toml ./
RUN python - <<'PY' > /tmp/requirements.txt
import tomllib
p = tomllib.load(open("pyproject.toml", "rb"))["project"]
print("\n".join(p["dependencies"] + p["optional-dependencies"]["dev"]))
PY
RUN pip install -r /tmp/requirements.txt
COPY . /app
EXPOSE 8000
CMD ["uvicorn", "adspy.api.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ---------- Worker geral (Chromium + ffmpeg + pg_dump para o backup) ----------
FROM mcr.microsoft.com/playwright/python:v1.63.0-noble AS worker
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_BREAK_SYSTEM_PACKAGES=1 \
    PYTHONPATH=/app
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg postgresql-client \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
RUN python3 - <<'PY' > /tmp/requirements.txt
import tomllib
p = tomllib.load(open("pyproject.toml", "rb"))["project"]
print("\n".join(p["dependencies"] + p["optional-dependencies"]["dev"]))
PY
RUN pip install -r /tmp/requirements.txt
COPY . /app
CMD ["python", "-m", "adspy.jobs.worker", "--queues", "enrich,media,compute,analyze,ops", "--scheduler"]
