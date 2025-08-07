FROM node:20-alpine AS assets

WORKDIR /build

# Tailwind toolchain
COPY package*.json ./
RUN npm ci

# Tailwind config + input.css
COPY app/web/static/css/ ./app/web/static/css
COPY app/web/static/js/ ./app/web/static/js
COPY tailwind.config.js ./

RUN npm run build:css

FROM python:3.11-slim

WORKDIR /app

# Fonts the PDF generator needs
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        fonts-dejavu fonts-liberation fontconfig && \
    rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code
COPY app/ ./app
COPY scripts/ ./scripts 
COPY alembic.ini .
COPY alembic/ ./alembic

# Bring in the pre-built Tailwind CSS (and anything else under web/static)
COPY --from=assets /build/app/web/static ./app/web/static

RUN printf '%s\n' \
  '#!/usr/bin/env sh' \
  'set -e' \
  'echo "[entrypoint] running migrations…"' \
  'alembic upgrade head' \
  'echo "[entrypoint] seeding database…"' \
  'python scripts/seed.py' \ 
  'echo "[entrypoint] starting Uvicorn…"' \
  'exec uvicorn app.main:app --host 0.0.0.0 --port 8000' \
  > /entrypoint.sh && chmod +x /entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
