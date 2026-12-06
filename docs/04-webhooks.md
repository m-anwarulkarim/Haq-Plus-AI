# 4. Real-Time Store Webhooks

## 8. Webhooks: instant catalog and order changes

HaqPlus can receive changes from your store as they happen instead of waiting for the next sync.

**Setup (owner or admin).** `POST /api/v1/integrations/webhook/rotate` creates a signing secret
(`whsec_...`), returns it **once** as `{"secret": "..."}` and enables the webhook. `GET
/api/v1/integrations/webhook` returns `{enabled, url, has_secret, events_last_24h, last_event_at}`;
`url` is a path (for example `/api/v1/webhooks/store/pk_abc123`), so put your HaqPlus API origin in
front of it. `POST .../enable`, `POST .../disable` and `DELETE .../webhook` (forget the secret and
disable) manage it, and `GET .../webhook/events?limit=50` lists recent deliveries with status,
type, time and error text. Admins have the same under
`/api/v1/admin/tenants/{id}/integration/webhook...` (rotate/enable/disable are audited). A saved
store connection is required; `PUT /api/v1/integrations` never changes the webhook secret or switch.

**Request.** `POST <origin>/api/v1/webhooks/store/<public_key>` (no API key header) with a JSON body
and three headers:

| Header | Value |
|--------|-------|
| `X-HaqPlus-Timestamp` | Unix time in seconds. Requests more than 5 minutes off our clock are rejected. |
| `X-HaqPlus-Signature` | `sha256=` + hex HMAC-SHA256 of `"<timestamp>.<raw body bytes>"` with your secret as the key. |
| `X-HaqPlus-Event-Id` | A unique id per event (up to 200 characters). Re-sending the same id is safe. |

Sign the exact bytes you send. Body: `{"event": "<type>", "event_id": "<same id, optional>", "data": ...}`.
Limits: 1 MB per request (`MAX_WEBHOOK_BYTES`), 600 requests per minute per tenant
(`WEBHOOK_RATE_LIMIT_PER_MINUTE`). Do the work inline: we answer within the request.

**Responses.** `200 {"status": "processed" | "ignored" | "duplicate"}`; `401` with the same body
`{"detail": "Invalid webhook request"}` for an unknown key, suspended tenant, disabled webhook,
missing/stale timestamp or wrong signature (these cases are indistinguishable on purpose); `413`
too large; `422` malformed or not applicable (a `failed` row is recorded; the same event id may be
sent again after you fix it); `429` rate limited (`Retry-After`). A replayed event id returns
`duplicate` and changes nothing.

**Events** (`data` is an object or a list of up to 500 objects, **in your store's own shape**):

| Event | `data` | Effect |
|-------|--------|--------|
| `product.upserted` | product object(s), normalised through your saved products mapping exactly like a sync | create/update those products (variants of those products are replaced); never deactivates anything else; recorded in sync runs with trigger `webhook`. Embedded categories are linked only when the mapping has a `categories` path. |
| `product.deleted` | product ids (`"p-7"`) or objects (id read with the mapping's `id` path); an object may add `"variant_id"` to remove only that variant | deactivates those products (and their variants) |
| `inventory.updated` | objects with the product id (mapping `id` path), optional `"variant_id"`, and any of price / stock / in-stock read with the mapping's `price`, `stock`, `in_stock` paths (the variant paths when `variant_id` is given and mapped) | updates only the fields provided; unknown products are skipped; a product whose stock comes from variants follows them |
| `order.created`, `order.updated` | order object(s) in your store's own shape, normalised through the **orders mapping** (section 9) | same upsert as the orders feed |
| `catalog.resync_requested` | anything | sets `next_sync_at = now` so the scheduler runs a full sync within about a minute; ignored (with a note) when automatic sync is not enabled |
| anything else | - | `ignored` |

Every event leaves a row in the delivery list (`processed`, `ignored` or `failed`, with an error
text); rows older than 30 days are removed. Only the body hash is kept, never the payload.

### Signing examples

```python
import hashlib, hmac, json, time, uuid, requests

secret, public_key = "whsec_...", "pk_..."
body = json.dumps({"event": "inventory.updated", "data": {"id": "p-7", "stock": 3}}).encode()
timestamp = str(int(time.time()))
signature = "sha256=" + hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
requests.post(
    f"https://api.example.com/api/v1/webhooks/store/{public_key}", data=body,
    headers={"Content-Type": "application/json", "X-HaqPlus-Timestamp": timestamp,
             "X-HaqPlus-Signature": signature, "X-HaqPlus-Event-Id": str(uuid.uuid4())},
)
```

```js
import crypto from "node:crypto";
const body = JSON.stringify({ event: "inventory.updated", data: { id: "p-7", stock: 3 } });
const timestamp = String(Math.floor(Date.now() / 1000));
const signature = "sha256=" + crypto.createHmac("sha256", secret).update(`${timestamp}.${body}`).digest("hex");
await fetch(`https://api.example.com/api/v1/webhooks/store/${publicKey}`, {
  method: "POST", body,
  headers: { "Content-Type": "application/json", "X-HaqPlus-Timestamp": timestamp,
             "X-HaqPlus-Signature": signature, "X-HaqPlus-Event-Id": crypto.randomUUID() },
});
```

```sh
BODY='{"event":"inventory.updated","data":{"id":"p-7","stock":3}}'
TS=$(date +%s)
SIG="sha256=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$WEBHOOK_SECRET" | sed 's/^.* //')"
curl -X POST "https://api.example.com/api/v1/webhooks/store/$PUBLIC_KEY" \
  -H "Content-Type: application/json" -H "X-HaqPlus-Timestamp: $TS" \
  -H "X-HaqPlus-Signature: $SIG" -H "X-HaqPlus-Event-Id: $(uuidgen)" -d "$BODY"
```
