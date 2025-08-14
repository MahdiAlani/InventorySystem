#!/usr/bin/env bash
set -euo pipefail

# Config
IMAGE_NAME="app"
CONTAINER_NAME="labapp"
ENV_FILE=".env"
DATA_DIR="/srv/labapp/data"             # host directory for persistence
DB_NAME="dev.db"                        # filename on host
DB_URL="sqlite:////app/data/${DB_NAME}" # container path

# Helpers
info() { echo -e "\033[1;34m[INFO]\033[0m $*"; }
warn() { echo -e "\033[1;33m[WARN]\033[0m $*"; }
die()  { echo -e "\033[1;31m[ERROR]\033[0m $*" >&2; exit 1; }

# Enter project root
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Pull latest code
info "Pulling latest code..."
git pull --ff-only || die "Git pull failed"

# Ensure persistent data dir
info "Ensuring data dir at ${DATA_DIR}..."
sudo mkdir -p "${DATA_DIR}"
sudo chown "$(id -u)":"$(id -g)" "${DATA_DIR}"

# Build image
info "Building image ${IMAGE_NAME}..."
docker build -t "${IMAGE_NAME}" .

# Prepare env args
if [ -f "${ENV_FILE}" ]; then
  ENV_ARGS=(--env-file "${ENV_FILE}")
else
  warn "Env file ${ENV_FILE} not found. Continuing without it."
  ENV_ARGS=()
fi

# Stop and remove old container if present
if docker ps -q -f "name=^/${CONTAINER_NAME}$" | grep -q .; then
  info "Stopping ${CONTAINER_NAME}..."
  docker stop "${CONTAINER_NAME}" >/dev/null
fi
if docker ps -aq -f "name=^/${CONTAINER_NAME}$" | grep -q .; then
  info "Removing ${CONTAINER_NAME}..."
  docker rm "${CONTAINER_NAME}" >/dev/null
fi

# Start new container with persistent volume
info "Starting ${CONTAINER_NAME}..."
docker run -d \
  --name "${CONTAINER_NAME}" \
  --restart=always \
  -p 8000:8000 \
  -v "${DATA_DIR}":/app/data \
  -e DATABASE_URL="${DB_URL}" \
  -e SQLITE_PATH="${DB_URL}" \
  "${ENV_ARGS[@]}" \
  "${IMAGE_NAME}"

info "Done. App is on port 8000."
