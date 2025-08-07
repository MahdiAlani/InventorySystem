###############################################################################
# 1) ASSET BUILD: Tailwind → web/static/css/main.css
###############################################################################
FROM node:20-alpine AS assets

WORKDIR /build

# Install and cache npm deps
COPY package*.json ./
RUN npm ci

# Copy only what Tailwind needs (your input.css & config)
COPY app/web/static/css/ ./app/web/static/css/
COPY tailwind.config.js ./

# Run your build:css script (assumes it reads from ./app/web/static/css/input.css
# and writes to ./app/web/static/css/main.css)
RUN npm run build:css


###############################################################################
# 2) APP IMAGE: Python + fonts + migrations + seed + Uvicorn
###############################################################################
FROM python:3.11-slim

WORKDIR /app

# Install fonts for your PDF/label generator
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      fonts-dejavu fonts-liberation fontconfig && \
    rm -rf /var/lib/apt/lists/*

# Install Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy your application code
COPY app/    ./app
COPY scripts/ ./scripts

# Bring in the prebuilt static assets
COPY --from=assets /build/app/web/static ./app/web/static

# Entrypoint: run migrations, seed, then Uvicorn
RUN printf '%s\n' \
  '#!/usr/bin/env sh' \
  'set -e' \
  'echo "[entrypoint] seeding database…"' \
  'python scripts/seed.py' \
  'echo "[entrypoint] starting Uvicorn…"' \
  'exec uvicorn app.main:app --host 0.0.0.0 --port 8000' \
  > /entrypoint.sh && chmod +x /entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
