#!/bin/sh
# Run on the dev server by the deploy-dev workflow. Usage: deploy-dev.sh [ref]
set -eu
cd "$(dirname "$0")/.."
git fetch --prune origin
git checkout --force --detach "origin/${1:-develop}" 2>/dev/null || git checkout --force --detach "${1:-develop}"
C="docker compose -f docker/docker-compose.devserver.yml"
$C build
# Migrate first: a failed migration aborts here, before the running containers are replaced.
$C run --rm --no-deps api alembic upgrade head
$C up -d --remove-orphans
docker image prune -f >/dev/null
