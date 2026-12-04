#!/usr/bin/env bash
# Build and (re)start the HaqPlus production stack. Safe to run repeatedly.
# Usage (on the server, inside the project folder):  ./deploy/deploy.sh
# First run creates .env with freshly generated secrets; export GOOGLE_API_KEY first to store it.
set -euo pipefail
cd "$(dirname "$0")/.."

COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env)

random_hex() { openssl rand -hex "$1"; }

create_env_if_missing() {
  [ -f .env ] && return
  echo ">> .env not found: creating it with generated secrets"
  cp .env.production.example .env
  local fernet admin
  fernet="$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')"
  admin="$(openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | cut -c1-40)"
  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(random_hex 24)|" .env
  sed -i "s|^ENCRYPTION_KEY=.*|ENCRYPTION_KEY=${fernet}|" .env
  sed -i "s|^ADMIN_SECRET=.*|ADMIN_SECRET=${admin}|" .env
  if [ -n "${GOOGLE_API_KEY:-}" ]; then
    sed -i "s|^GOOGLE_API_KEY=.*|GOOGLE_API_KEY=${GOOGLE_API_KEY}|" .env
  else
    echo "!! GOOGLE_API_KEY is empty: chat answers 503 until you set it in .env"
  fi
  chmod 600 .env
}

wait_for() { # url, label
  for _ in $(seq 1 60); do
    if curl -fsS -m 4 "$1" >/dev/null 2>&1; then echo ">> $2 is up"; return 0; fi
    sleep 3
  done
  echo "!! $2 did not become healthy: ${COMPOSE[*]} logs --tail 80"; return 1
}

create_env_if_missing
set -a; . ./.env; set +a

echo ">> building images (first build takes several minutes)"
"${COMPOSE[@]}" build

echo ">> starting database"
"${COMPOSE[@]}" up -d db
for _ in $(seq 1 40); do
  [ "$("${COMPOSE[@]}" ps --format '{{.Health}}' db)" = "healthy" ] && break
  sleep 3
done

echo ">> applying migrations"
"${COMPOSE[@]}" run --rm --no-deps backend alembic upgrade head

echo ">> caching embedding models (the first deploy downloads ~600 MB; later runs are instant)"
"${COMPOSE[@]}" run --rm --no-deps backend python -m app.scripts.warm_models \
  || echo "!! model warm-up failed; the API still starts and retries the download in the background"

echo ">> starting services"
"${COMPOSE[@]}" up -d

wait_for "http://127.0.0.1:${BACKEND_PORT:-18001}/api/v1/health" "backend"
wait_for "http://127.0.0.1:${FRONTEND_PORT:-13001}/login" "frontend"
"${COMPOSE[@]}" ps
