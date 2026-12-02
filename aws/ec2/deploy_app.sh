#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/hotel-booking/app}"
DEPLOY_ENV_FILE="${DEPLOY_ENV_FILE:-/etc/hotel-booking/runtime.env}"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run deployment as root so the env file remains protected." >&2
  exit 1
fi
if [[ ! -f "$DEPLOY_ENV_FILE" ]]; then
  echo "Runtime env file not found: $DEPLOY_ENV_FILE" >&2
  exit 1
fi
if [[ "$(stat -c '%a' "$DEPLOY_ENV_FILE")" != "600" ]]; then
  echo "Runtime env file must have mode 600." >&2
  exit 1
fi
if [[ ! -f "$APP_DIR/docker-compose.yml" ]]; then
  echo "Application source not found at $APP_DIR. Clone or sync it first." >&2
  exit 1
fi

cd "$APP_DIR"
docker compose \
  --env-file "$DEPLOY_ENV_FILE" \
  build
docker compose \
  --env-file "$DEPLOY_ENV_FILE" \
  up --detach --remove-orphans
docker compose --env-file "$DEPLOY_ENV_FILE" ps
echo "Deployment started. Verify readiness locally and through the HTTPS ingress."
