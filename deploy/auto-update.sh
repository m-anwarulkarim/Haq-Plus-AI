#!/usr/bin/env bash
# Poll origin/main and run ./deploy/deploy.sh only when new commits arrive.
# Protected by flock so concurrent timer ticks never overlap.
set -euo pipefail

cd "$(dirname "$0")/.."
LOCK_FILE="/tmp/haqplus-autoupdate.lock"

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  exit 0
fi

git fetch origin main --quiet
LOCAL="$(git rev-parse HEAD)"
REMOTE="$(git rev-parse origin/main)"

if [ "$LOCAL" = "$REMOTE" ]; then
  exit 0
fi

echo ">> New commit detected: $LOCAL -> $REMOTE"
cp .env /tmp/haqplus.env.bak
git reset --hard origin/main
cp /tmp/haqplus.env.bak .env
chmod 600 .env
chmod +x deploy/deploy.sh deploy/auto-update.sh
./deploy/deploy.sh
echo ">> Auto-update completed at $(date -Is)"
