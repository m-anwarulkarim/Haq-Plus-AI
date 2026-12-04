# HaqPlus AI

Multi-tenant AI ordering and analytics platform. A store connects its product and order APIs; an AI assistant (embedded as a chat widget) finds products by text or photo and takes orders; the owner monitors sales and problems from a dashboard. Voice calling (LiveKit + local SIP) is planned for later.

## Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js (App Router, TypeScript), Tailwind v4, shadcn/ui (shared `cn`) |
| Backend | Python 3.12, FastAPI, async SQLAlchemy 2, Alembic |
| AI | LangChain, LangGraph (Postgres checkpointer), LangMem (long-term memory), Gemini via `langchain-google-genai` (Claude also supported) |
| Search | CLIP (fastembed/ONNX, 512-d) + pgvector HNSW; multilingual MiniLM for memory |
| Database | PostgreSQL 17 + pgvector |
| Runtime | Docker Compose |

## Run

```bash
cp .env.example .env            # set POSTGRES_PASSWORD, ENCRYPTION_KEY (see file), optionally ANTHROPIC_API_KEY
docker compose up -d --build
docker compose run --rm backend alembic upgrade head
docker compose exec -T backend python -m app.scripts.create_tenant "My Store" my-store
```

The last command prints a **public key** (`pk_...`, goes in the website widget) and a **secret key** (`sk_...`, shown once; it is the dashboard login and server-to-server credential).

| Service | URL |
|---------|-----|
| Dashboard | http://localhost:30001 (log in with the secret key) |
| Chat widget embed code | Dashboard → Settings → Chat widget (shows your own public key) |
| API | http://localhost:8001/api/v1 (docs at `/docs` in development only) |
| Postgres | 127.0.0.1:5432 |

Without `GOOGLE_API_KEY` (or `ANTHROPIC_API_KEY` if `LLM_MODEL` uses Anthropic) everything works except chat, which answers `503`.

### Connect your store

In Settings → Integrations enter your store's products and orders API URLs, its auth token and the field mapping, then press **Sync now** on the Products page. Embed the assistant on your site with the code from Settings → Chat widget.

## How it works

- **Tenants and keys.** Public key (`X-Public-Key`) identifies the tenant for customer-facing widget calls. Secret key (`Authorization: Bearer`) is full tenant access. Only a SHA-256 hash of the secret is stored. The tenant always comes from the key, never from request data.
- **Store integration.** The owner saves their `GET products` and `POST orders` URLs, an auth header (encrypted at rest) and a field mapping. Products are upserted and tenant-scoped; products missing from a later sync are deactivated. Orders are pushed with an `Idempotency-Key`.
- **Order flow (LangGraph).** `assistant` → `read_tools` (product search, memory) / `validate_order` / `submit_order`. Prices and totals are computed from the database, never from the model. An order must be proposed in one customer turn and confirmed in a later one. Placement is idempotent and race-safe; a crashed push is retried.
- **Memory.** Session state lives in the Postgres checkpointer (`thread_id = tenant:conversation`); long-term preferences in LangMem under namespace `(memories, tenant, customer_ref)`.
- **Image search.** Product images are embedded in the background after each sync (`POST /products/index-images` to run manually). `POST /chat/image` embeds the customer's photo, finds similar products for that tenant and gives them to the assistant.
- **Analytics.** `/analytics/summary` (today's sales, pending/failed orders, conversion, 7-day trend, recent problems, integration health). Timezone: `BUSINESS_TIMEZONE` (default `Asia/Dhaka`).

## API

| Auth | Endpoint |
|------|----------|
| public key | `POST /chat`, `POST /chat/image` (rate limited per key) |
| secret key | `GET /me`, `GET/PUT /integrations`, `POST /integrations/sync`, `GET /products`, `POST /products/index-images`, `GET /products/index-status`, `GET /orders`, `GET /analytics/summary` |
| none | `GET /health` |

`customer_ref` (widget-generated anonymous id) must be 16–100 chars of `[A-Za-z0-9_-]` and unguessable; it scopes a customer's memory.

## Security notes and known limits

- Tenant-supplied URLs are fetched with an SSRF guard: public IPs only, DNS resolved once and the connection pinned to that IP (Host/SNI preserved), no redirects, size and time caps. The app refuses to start with `ALLOW_PRIVATE_INTEGRATION_URLS=true` when `ENVIRONMENT=production` (the default). API docs exist only in development.
- Prompt injection: tool results and memories are treated as data; the model cannot choose the tenant, prices or other tenants' ids. The proposal/confirmation turn gate is enforced in code, but "the customer said yes" is still the model's judgement. For hard guarantees add an explicit **Confirm** button in the widget that sends a signed confirmation to the API.
- The rate limiter and the per-conversation turn lock are in-process. With several API replicas use a shared limiter and sticky routing per conversation.
- Tenant isolation is enforced in code and covered by tests; the schema does not yet use composite `(tenant_id, id)` foreign keys.
- No lockfile yet; dependencies use `>=` pins. Pin and lock before production.

## Development

```bash
docker compose build backend
docker compose run --rm backend python -m pytest -q -p no:cacheprovider      # real Postgres test DB (<db>_test)
docker compose run --rm backend ruff check --no-cache app tests alembic
docker compose run --rm backend alembic check                                  # model/migration drift
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

Layout: `backend/app/{api,core,db,models,schemas,services,agents,integrations}`, `frontend/src/{app,features,components,config,lib}`; migrations in `backend/alembic/versions`.

## Roadmap

1. Streaming replies and an explicit confirm button in the widget.
2. Dashboard user accounts (JWT) in addition to the secret key; key rotation UI.
3. Shared rate limiting (Redis) and per-IP limits at the gateway.
4. Voice calling: LiveKit + SIP trunk proof of concept with a Bangladeshi provider, then the same LangGraph agent behind STT/TTS.
