#!/bin/sh
# Run on the dev server by the deploy-dev workflow. Usage: deploy-dev.sh [ref]
set -eu
cd "$(dirname "$0")/.."
git fetch --prune origin
git checkout --force --detach "origin/${1:-main}" 2>/dev/null || git checkout --force --detach "${1:-main}"
# API container runs `alembic upgrade head` on start (see backend/Dockerfile).
docker compose -f docker/docker-compose.devserver.yml up -d --build --remove-orphans
docker image prune -f >/dev/null
