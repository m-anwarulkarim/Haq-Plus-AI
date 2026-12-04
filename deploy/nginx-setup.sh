#!/usr/bin/env bash
# Adds ONE new nginx site for HaqPlus and obtains a Let's Encrypt certificate for it.
# It never edits other sites: if the nginx config test fails the new site is removed again.
# Works behind the Cloudflare proxy (Full mode): the site first starts with a temporary
# self-signed certificate, which also serves the ACME challenge, then switches to the real one.
# Usage (as root, on the server):  ./deploy/nginx-setup.sh <hostname>
set -euo pipefail
cd "$(dirname "$0")/.."

HOST="${1:?usage: nginx-setup.sh <hostname>}"
[ -f .env ] && set -a && . ./.env && set +a
BACKEND_PORT="${BACKEND_PORT:-18001}"
FRONTEND_PORT="${FRONTEND_PORT:-13001}"

AVAILABLE="/etc/nginx/sites-available/haqplus"
ENABLED="/etc/nginx/sites-enabled/haqplus"
WEBROOT="/var/www/haqplus-acme"
TMP_DIR="/etc/nginx/haqplus-selfsigned"
LE_DIR="/etc/letsencrypt/live/${HOST}"

render() { # cert, key
  sed -e "s|__HOST__|${HOST}|g" \
      -e "s|__BACKEND_PORT__|${BACKEND_PORT}|g" \
      -e "s|__FRONTEND_PORT__|${FRONTEND_PORT}|g" \
      -e "s|__CERT__|$1|g" -e "s|__KEY__|$2|g" \
      deploy/nginx/haqplus.conf.template > "$AVAILABLE"
  ln -sf "$AVAILABLE" "$ENABLED"
  if ! nginx -t; then
    echo "!! nginx config test failed: removing the HaqPlus site, nothing else was changed"
    rm -f "$ENABLED"
    exit 1
  fi
  nginx -s reload   # graceful: existing connections and other sites keep working
}

mkdir -p "$WEBROOT" "$TMP_DIR"

if [ -f "${LE_DIR}/fullchain.pem" ]; then
  echo ">> certificate already present, (re)rendering the site with it"
  render "${LE_DIR}/fullchain.pem" "${LE_DIR}/privkey.pem"
else
  if [ ! -f "${TMP_DIR}/fullchain.pem" ]; then
    openssl req -x509 -nodes -newkey rsa:2048 -days 30 -subj "/CN=${HOST}" \
      -keyout "${TMP_DIR}/privkey.pem" -out "${TMP_DIR}/fullchain.pem" 2>/dev/null
    chmod 600 "${TMP_DIR}/privkey.pem"
  fi
  echo ">> starting the site with a temporary certificate"
  render "${TMP_DIR}/fullchain.pem" "${TMP_DIR}/privkey.pem"

  echo ">> requesting the Let's Encrypt certificate for ${HOST}"
  certbot certonly --webroot -w "$WEBROOT" -d "$HOST" --non-interactive --agree-tos \
    --deploy-hook "nginx -s reload" \
    $( [ -n "${CERTBOT_EMAIL:-}" ] && echo "-m ${CERTBOT_EMAIL}" || echo "--register-unsafely-without-email" )

  echo ">> switching the site to the real certificate"
  render "${LE_DIR}/fullchain.pem" "${LE_DIR}/privkey.pem"
fi
echo ">> done: https://${HOST}"
