#!/usr/bin/env bash
set -euo pipefail

# Config
IMAGE_NAME="app"
CONTAINER_NAME="labapp"
ENV_FILE=".env"
DATA_DIR="/srv/labapp/data"              # host directory
DB_NAME="dev.db"                         # filename on host inside DATA_DIR
DB_URL="sqlite:////app/data/${DB_NAME}"  # in container path

# Helpers
info() { echo -e "\033[1;34m[INFO]\033[0m $*"; }
warn() { echo -e "\033[1;33m[WARN]\033[0m $*"; }
die()  { echo -e "\033[1;31m[ERROR]\033[0m $*" >&2; exit 1; }

# Enter project root
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Pull latest code
info "Pulling latest code from Git..."
git pull --ff-only || die "Git pull failed"

# Ensure persistent data directory
info "Ensuring data dir at ${DATA_DIR}..."
sudo mkdir -p "${DATA_DIR}"
sudo chown "$(id -u)":"$(id -g)" "${DATA_DIR}"

# Backup DB if it exists
if [ -f "${DATA_DIR}/${DB_NAME}" ]; then
  TS="$(date +%F-%H%M%S)"
  cp "${DATA_DIR}/${DB_NAME}" "${DATA_DIR}/${DB_NAME}.bak.${TS}"
  info "Backup written to ${DATA_DIR}/${DB_NAME}.bak.${TS}"
fi

# Build image
info "Building Docker image '${IMAGE_NAME}'..."
docker build -t "${IMAGE_NAME}" .

# Prepare env args
if [ -f "${ENV_FILE}" ]; then
  ENV_ARGS=(--env-file "${ENV_FILE}")
else
  warn "Env file '${ENV_FILE}' not found. Continuing without it."
  ENV_ARGS=()
fi

# Dry run Alembic to SQL for review
info "Generating Alembic plan (dry run)..."
docker run --rm \
  -v "${DATA_DIR}":/app/data \
  -e DATABASE_URL="${DB_URL}" \
  -e SQLITE_PATH="${DB_URL}" \
  "${ENV_ARGS[@]}" \
  "${IMAGE_NAME}" \
  sh -lc 'alembic upgrade head --sql' > /tmp/alembic_plan.sql || true
info "Plan written to /tmp/alembic_plan.sql"
grep -nE "DROP TABLE|DROP COLUMN|ALTER TABLE .* DROP" /tmp/alembic_plan.sql || true

# Apply Alembic migrations for real
info "Applying Alembic migrations..."
docker run --rm \
  -v "${DATA_DIR}":/app/data \
  -e DATABASE_URL="${DB_URL}" \
  -e SQLITE_PATH="${DB_URL}" \
  "${ENV_ARGS[@]}" \
  "${IMAGE_NAME}" \
  sh -lc 'alembic upgrade head'

# Stop and remove existing app container
if docker ps -q -f "name=^/${CONTAINER_NAME}$" | grep -q .; then
  info "Stopping existing container '${CONTAINER_NAME}'..."
  docker stop "${CONTAINER_NAME}"
fi
if docker ps -aq -f "name=^/${CONTAINER_NAME}$" | grep -q .; then
  info "Removing old container '${CONTAINER_NAME}'..."
  docker rm "${CONTAINER_NAME}"
fi

# Start new app container with directory bind mount
info "Starting new container '${CONTAINER_NAME}'..."
docker run -d \
  --name "${CONTAINER_NAME}" \
  --restart=always \
  -p 8000:8000 \
  -v "${DATA_DIR}":/app/data \
  -e DATABASE_URL="${DB_URL}" \
  -e SQLITE_PATH="${DB_URL}" \
  "${ENV_ARGS[@]}" \
  "${IMAGE_NAME}"

info "Deployment complete. App should be live on port 8000."
info "Verify: docker inspect ${CONTAINER_NAME} | grep -A6 Mounts"
