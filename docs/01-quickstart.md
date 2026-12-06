# 1. Platform Overview & Quickstart

HaqPlus AI is a multi-tenant commerce intelligence and live communication platform. One store tenant account powers four modular capabilities that can be enabled or disabled independently per store:

| Module | Feature Switch | What It Powers |
|--------|----------------|----------------|
| **AI Shopping Chat** | `chat_enabled` | Conversational product search, variant Q&A, live stock/price verification, and in-chat Cash-on-Delivery order placement |
| **Visual Image Search** | `image_search_enabled` | Customers upload a product photo to find matching items in your catalog |
| **Live Voice Calling** | `live_call_enabled` | Free browser-to-admin WebRTC voice calls (LiveKit) with real admin presence, call history, and 1-click admin-to-visitor callbacks |
| **Web Push Wakeup** | `web_push_enabled` | Zero-Firebase VAPID Web Push notifications that wake locked mobile/desktop browsers within ~1 second when a call or callback arrives |
| **Merchant Admin AI Suite** | `merchant_ai_enabled` | 8 server-to-server Admin AI APIs: 1-Photo Auto Product Listing + Background Cleanup, Paste-to-Order, Landing & Ad Copy, COD Risk, Recovery, Daily Brief, Review Reply & Admin Copilot |

---

## Authentication: Public Key vs. Secret Key

When a tenant is created (or when a new key pair is issued under **Settings → API Keys**), HaqPlus generates a paired credential:

1. **Public Key (`pk_...`)** — Safe to ship in storefront HTML/JavaScript. Sent in the `X-Public-Key` header for customer-facing endpoints (chat widget, image search, starting a live call, visitor callback polling, and visitor Web Push subscription).
2. **Secret Key (`sk_...`)** — **Server-side only.** Never expose in browser bundles. Sent in `Authorization: Bearer sk_...` from your store's backend proxy for admin-only endpoints (polling incoming calls, accepting/rejecting calls, initiating admin callbacks, admin Web Push subscription, and catalog/order management).

> **Multi-key support:** A single store tenant can hold multiple active key pairs (for example, one key pair for the web storefront and another for a mobile app or staging server). Revoking one key does not affect the others.

---

## Quick Integration Checklist

Depending on which modules are enabled for a store, connect only what you need:

### A. AI Chat + Automated Catalog & Orders
1. Expose a `GET` **Product Feed URL** (`JSON`, `CSV`, or `XML`) — see **2. Catalog Sync**.
2. Expose a `POST` **Order Receiver URL** (`orders_url`) so confirmed chat orders land straight in your store database — see **3. AI Chat & Orders**.
3. *(Optional)* Add `validate_url` for live shipping calculation & stock check, and **Webhooks** (`POST /api/v1/webhooks/store/<public_key>`) for instant stock updates — see **4. Webhooks**.
4. Embed `<script src="https://ai.kaziai.tech/widget.js" data-public-key="pk_..." data-api-url="https://ai.kaziai.tech" async></script>` on your storefront.

### B. Free Website-to-Admin Voice Calling & Web Push Wakeup
1. Store your **`pk_...`** (for the storefront call button) and **`sk_...`** (on your server proxy for the admin navbar call center) — see **5. Live Voice Call**.
2. Serve `/haqplus-push-sw.js` from the root of your store domain (downloadable directly from `GET /api/v1/push/haqplus-push-sw.js`) so locked mobile & desktop browsers wake up on incoming calls and callbacks — see **6. Web Push Wakeup**.

---

## Endpoint Summary

| Direction | Endpoint | Auth | Module |
|-----------|----------|------|--------|
| You → HaqPlus | `POST /api/v1/webhooks/store/<public_key>` | `X-HaqPlus-Signature` (HMAC-SHA256) | Webhooks |
| HaqPlus → You | `GET {products_url}` / `GET {categories_url}` | Custom auth header | Catalog Sync |
| HaqPlus → You | `POST {orders_url}` / `POST {validate_url}` | Custom auth header | AI Orders |
| Storefront → HaqPlus | `POST /api/v1/calls/start`, `GET /api/v1/calls/visitor/poll` | `X-Public-Key: pk_...` | Live Call |
| Store Backend → HaqPlus | `GET /api/v1/calls/incoming`, `POST /api/v1/calls/callback` | `Authorization: Bearer sk_...` | Live Call |
| Storefront / Backend → HaqPlus | `GET /api/v1/push/config`, `POST /api/v1/push/subscribe` | `X-Public-Key` or `Bearer sk_...` | Web Push |
| Store Backend → HaqPlus | `POST /api/v1/merchant-ai/*` (`product-from-photo`, `parse-order`, `landing-copy`, etc.) | `Authorization: Bearer sk_...` | Merchant AI Suite |
