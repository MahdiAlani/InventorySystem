#!/usr/bin/env bash
set -euo pipefail

# ─── Config ─────────────────────────────────────────────────
IMAGE_NAME="app"
CONTAINER_NAME="labapp"
ENV_FILE=".env"

# ─── Helpers ────────────────────────────────────────────────
function info { echo -e "\033[1;34m[INFO]\033[0m $*"; }
function warn { echo -e "\033[1;33m[WARN]\033[0m $*"; }
function die  { echo -e "\033[1;31m[ERROR]\033[0m $*" >&2; exit 1; }

# ─── Enter project dir ──────────────────────────────────────
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# ─── Git pull ───────────────────────────────────────────────
info "Pulling latest code from Git…"
git pull --ff-only || die "Git pull failed"

# ─── Stop & remove existing container ───────────────────────
if docker ps -q -f "name=^/${CONTAINER_NAME}$" | grep -q .; then
  info "Stopping existing container '${CONTAINER_NAME}'…"
  docker stop "${CONTAINER_NAME}"
fi

if docker ps -aq -f "name=^/${CONTAINER_NAME}$" | grep -q .; then
  info "Removing old container '${CONTAINER_NAME}'…"
  docker rm "${CONTAINER_NAME}"
fi

# ─── Build image ────────────────────────────────────────────
info "Building Docker image '${IMAGE_NAME}'…"
docker build -t "${IMAGE_NAME}" .

# ─── Run container ──────────────────────────────────────────
if [ ! -f "${ENV_FILE}" ]; then
  warn "Env file '${ENV_FILE}' not found. Continue without it."
  ENV_ARG=""
else
  ENV_ARG="--env-file ${ENV_FILE}"
fi

info "Starting new container '${CONTAINER_NAME}'…"
docker run -d \
  --name "${CONTAINER_NAME}" \
  --restart=always \
  ${ENV_ARG} \
  -p 8000:8000 \
  "${IMAGE_NAME}"

info "Deployment complete! App should be live on port 8000."
