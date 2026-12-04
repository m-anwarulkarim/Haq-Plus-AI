#!/usr/bin/env bash
# Adds ONE new nginx site for HaqPlus and gets a Let's Encrypt certificate for it.
# It never edits other sites: if the nginx config test fails the new site is removed again.
# Usage (as root, on the server):  ./deploy/nginx-setup.sh <hostname>
set -euo pipefail
cd "$(dirname "$0")/.."

HOST="${1:?usage: nginx-setup.sh <hostname>}"
[ -f .env ] && set -a && . ./.env && set +a
BACKEND_PORT="${BACKEND_PORT:-18001}"
FRONTEND_PORT="${FRONTEND_PORT:-13001}"

AVAILABLE="/etc/nginx/sites-available/haqplus"
ENABLED="/etc/nginx/sites-enabled/haqplus"

sed -e "s|__HOST__|${HOST}|g" \
    -e "s|__BACKEND_PORT__|${BACKEND_PORT}|g" \
    -e "s|__FRONTEND_PORT__|${FRONTEND_PORT}|g" \
    deploy/nginx/haqplus.conf.template > "$AVAILABLE"
ln -sf "$AVAILABLE" "$ENABLED"

if ! nginx -t; then
  echo "!! nginx config test failed: removing the HaqPlus site, nothing else was changed"
  rm -f "$ENABLED"
  exit 1
fi
nginx -s reload   # graceful: existing connections and other sites keep working

echo ">> requesting the certificate for ${HOST}"
certbot --nginx -d "${HOST}" --non-interactive --agree-tos --redirect \
  $( [ -n "${CERTBOT_EMAIL:-}" ] && echo "-m ${CERTBOT_EMAIL}" || echo "--register-unsafely-without-email" )

nginx -t && nginx -s reload
echo ">> done: https://${HOST}"
