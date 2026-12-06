# 7. Platform Admin: VPS Deployment & Migration Guide

This guide is for the **Platform Owner** managing the self-hosted HaqPlus AI + LiveKit + Web Push infrastructure. Everything runs inside Docker Compose so you can migrate to any new Ubuntu VPS in minutes.

---

## 1. Required DNS Records

Point three DNS `A` records to your VPS IPv4 address:

| Hostname | Cloudflare Proxy | Target Port / Service |
|----------|------------------|-----------------------|
| `ai.yourdomain.com` | Proxied or DNS-only | Host Nginx → `127.0.0.1:13001` (UI) & `127.0.0.1:18001` (`/api/v1`) |
| `rtc.yourdomain.com` | **DNS only (Grey Cloud)** | Host Nginx SSL WebSocket → `127.0.0.1:7880` (LiveKit signaling) |
| `turn.yourdomain.com` *(optional)* | **DNS only (Grey Cloud)** | LiveKit built-in TURN if enabled |

Open firewall ports on the VPS:
```sh
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 7881/tcp
ufw allow 50000:50100/udp
```

---

## 2. Environment Variables (`.env`)

Copy `.env.production.example` to `.env` in `/opt/haqplus`:

```ini
PUBLIC_URL=https://ai.kaziai.tech
POSTGRES_USER=haqplus
POSTGRES_DB=haqplus
POSTGRES_PASSWORD=<strong-random-password>
ENCRYPTION_KEY=<urlsafe-base64-32-bytes>
ADMIN_SECRET=<24+-char-platform-admin-password>

GOOGLE_API_KEY=<gemini-api-key>
LLM_MODEL=google_genai:gemini-3.5-flash

CORS_ORIGINS='["https://ai.kaziai.tech","https://www.seedbd.shop","https://olisz.com"]'

# LiveKit WebRTC Server
LIVEKIT_URL=wss://rtc.haqplus.com
LIVEKIT_API_KEY=<livekit-api-key>
LIVEKIT_API_SECRET=<livekit-api-secret>

# Multi-Tenant Web Push VAPID Keys (1 pair serves all tenants)
VAPID_PUBLIC_KEY=<generated-public-key>
VAPID_PRIVATE_KEY=<generated-private-key>
VAPID_SUBJECT=mailto:support@haqplus.com
```

### Generating Fresh VAPID Keys (One Command)
```sh
docker compose -f docker-compose.prod.yml run --rm backend python -m app.scripts.generate_vapid
```
*(When migrating an existing database to a new VPS, **copy your existing `ENCRYPTION_KEY`, `VAPID_PUBLIC_KEY`, and `VAPID_PRIVATE_KEY`** from the old `.env` so existing encrypted customer records and browser push subscriptions continue working without re-subscribing!)*

---

## 3. Starting LiveKit & Platform Services

- If the VPS does **not** already run a LiveKit container, copy `deploy/livekit.yaml.example` to `deploy/livekit.yaml`, set your `LIVEKIT_API_KEY: <LIVEKIT_API_SECRET>`, and start with the `livekit` profile:
  ```sh
  docker compose -p kazi-ai -f docker-compose.prod.yml --profile livekit up -d --build
  ```
- If the VPS already runs a standalone LiveKit container on port `7880`, omit `--profile livekit`:
  ```sh
  docker compose -p kazi-ai -f docker-compose.prod.yml up -d --build
  docker exec kazi-ai-backend-1 alembic upgrade head
  ```

---

## 4. Managing Tenant Feature Tiers

Open `https://ai.kaziai.tech/admin/tenants/<tenant_id>/settings` to toggle features per store in real time:
- **Active** — Master kill-switch for suspended or unpaid accounts.
- **Chat enabled** — AI shopping chat & automated order placement.
- **Image search enabled** — Visual photo search.
- **Live voice call enabled (LiveKit)** — Free website-to-admin calling & callbacks.
- **Web Push call wakeup enabled** — Instant background push alerts for locked browsers/phones.
