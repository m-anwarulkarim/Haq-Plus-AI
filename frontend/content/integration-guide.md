# HaqPlus AI - Store Integration Guide

This guide is for the developer who connects a store's backend to HaqPlus AI. HaqPlus reads your
product catalog over HTTP, keeps it fresh, lets the shopping assistant answer questions about it,
and sends confirmed orders back to you.

Two HTTP endpoints on your side are required, three more are optional:

| Direction | Your endpoint | What HaqPlus does |
|-----------|---------------|-------------------|
| Catalog   | `products_url` (and optionally `categories_url`) | `GET`s it on a schedule or on demand |
| Orders    | `orders_url`  | `POST`s each confirmed order to it (retried on temporary failures, section 6) |
| Verification (optional) | `validate_url` | `POST`s a pending order to check price and stock first (section 7) |
| Order status feed (optional) | `orders_sync_url` | `GET`s your orders and their status (section 9) |
| Webhooks (optional, you call us) | `POST /api/v1/webhooks/store/<public_key>` | receives signed product, stock and order events (section 8) |

Both calls carry one authentication header that you choose (see "Authentication").

---

## 1. Requirements for the product feed

- A `GET` URL that returns `200` with the catalog as JSON, CSV or XML.
- Public `http://` or `https://` host. Private/loopback/link-local addresses, URLs with
  `user:password@`, and non-http(s) schemes are rejected. HaqPlus resolves DNS once and connects
  to that address (no DNS rebinding).
- Redirects are NOT followed (a `3xx` answer is an error). Give the final URL.
- At most 5 MB per response (per page). The network timeout is 10 seconds per request.
- A full sync (all pages) is stopped after 300 seconds (server setting `SYNC_DEADLINE_SECONDS`).
- Every product needs a stable **id** (any string or number, up to 200 chars), a **name** and a
  **price** (a number or numeric text). Items missing any of these are skipped and counted.
- Ids starting with `manual-` are reserved for products created by the platform admin; feed items
  with such ids are ignored.

### Authentication

You choose a header name (default `Authorization`) and a token. HaqPlus sends the token verbatim
as that header's value on every request to your store (catalog, categories, orders), for example
`Authorization: Bearer abc123` or `X-Api-Key: abc123`. The token is stored encrypted and is never
returned by the HaqPlus API (only `has_auth_token: true`).

### Response formats

Set `response_format` to `json` (default), `csv` or `xml`. The `Content-Type` header is only used
to improve error messages; the configured format decides how the body is parsed.

- **JSON** - any structure. Limits: nesting depth 40, 3,000,000 values.
- **CSV** - first row is the header; one product per row. Delimiter is detected among `,` `;`
  tab `|`. UTF-8 (a BOM is fine). Limits: 100,000 rows, 300 columns, 100,000 characters per cell.
  Every column name becomes a key, so `items_path` stays empty and paths are column names
  (`price`, `image url` or, for names that contain dots, the exact header such as `image.url`).
  CSV is flat: it cannot carry variants.
- **XML** - converted deterministically: attributes become `@name` keys, a text-only element
  becomes a string, repeated sibling tags become a list, an element with attributes and text keeps
  the text under `#text`, and the root element is the first path segment. DTDs and entities are
  rejected (entity-expansion attacks are impossible). Limits: depth 40. Caveat: when only ONE
  child exists, XML cannot tell a list from a single value; HaqPlus treats a single object found at
  `items_path`, and at `variants.path` / `categories`, as a one-element list.

---

## 2. Mapping: telling HaqPlus where each field lives

The mapping is a JSON object of **paths** into your payload. Only the keys below are accepted;
unknown keys are rejected with HTTP 422 when saving.

### Path syntax

- Dot-separated keys: `data.product.name`.
- List index: `images.0.url`.
- Wildcard `[]` collects from every element of a list: `categories[].name` gives all names;
  `groups[].items[].id` flattens nested lists.
- An empty path (`""`) means the document itself (use for `items_path` when the response is a list).
- A missing value is simply "absent" and never an error. Max 200 characters; letters, digits,
  `_ - @ : $`, space, `.` and `[]` only.

### Keys

| Key | Default | Meaning |
|-----|---------|---------|
| `items_path` | `""` | Path to the list of products |
| `id` | `id` | Unique product id |
| `name` | `name` | Product name (max 300 chars) |
| `price` | `price` | Selling price. Accepts numbers or text like `"1,299.50"`, `"৳ 450"`. Rounded to 2 decimals; negative or absurd values make the item invalid |
| `price_divisor` | none | Divide every price by this (e.g. `100` when prices are in cents). Must be > 0 |
| `currency` | none | Path to a 3-letter currency code |
| `default_currency` | `BDT` | Used when `currency` is unmapped or invalid |
| `compare_at_price` | none | Original/"was" price |
| `description` | `description` | Max 2000 chars kept |
| `image_url` | `image_url` | Main image; must be an http(s) URL |
| `images` | none | Path to a list (or single value) of images: strings or objects with `url`/`src`/`image_url`/`original`/`large`/`href`. The first valid http(s) URL wins; `image_url` is tried first |
| `sku`, `brand` | none | Text fields |
| `url` | none | Product page URL (http/https only) |
| `tags` | none | A list or a comma-separated string |
| `stock` | none | Integer stock quantity. Negative becomes 0; non-numeric becomes "unknown" |
| `in_stock` | none | Availability flag/text (see below) |
| `in_stock_true_values` | `[true,"true","1","yes","instock","in_stock","available"]` | Values (case-insensitive) that mean "in stock"; any other present value means "out of stock" |
| `categories` | none | Path to a list of category names/ids/objects, or a comma-separated string |
| `category_id`, `category_name`, `category_parent` | `id`, `name`, none | When `categories` holds objects: paths inside each object |
| `attributes` | none | `{ "Label": "path" }` for free facts such as fabric or origin (max 30). Lists are joined with `, ` |
| `updated_at` | none | ISO-8601 timestamp or epoch seconds/milliseconds |
| `variants` | none | See below |
| `category_feed` | none | How to read the separate `categories_url` feed (see below) |

**Stock semantics.** HaqPlus never invents stock. If `stock` and `in_stock` are both unmapped or
empty, availability is "unknown" (stored as `null`) and the assistant says it does not know. If
only `stock` is mapped, `in_stock` is `stock > 0`. If both are present, the explicit `in_stock`
wins. A product with variants and no product-level stock takes its availability from its variants
(in stock if any variant is, out of stock if all known variants are not).

**Variants** (`variants` object; all paths are relative to one variant):

| Key | Meaning |
|-----|---------|
| `path` | (required) path from the product to the variant list |
| `id`, `sku`, `title` | Variant identity. The id falls back to `sku`, then `title`, then the option values |
| `price` | Variant price; **absent means "same as the product price"** |
| `stock`, `in_stock` | Same semantics as for products |
| `image_url` | Variant image |
| `options` | Either an object `{ "Size": "size", "Colour": "color" }` (label to path), or ONE path to an object (`{"size":"M"}`) or to a list of name/value pairs |
| `option_name`, `option_value` | Keys inside each pair when `options` is a list (defaults `name`, `value`) |

Up to 200 variants per product are read. The order shown to customers is not guaranteed to match the feed order.

**Categories feed.** If your categories live in a separate endpoint, set `categories_url` on the
integration and `category_feed` in the mapping: `{ "items_path": "...", "id": "...", "name": "...",
"parent": "..." }`. Products may then reference categories by id (or name); the feed supplies names
and the parent-child tree. A failing categories feed marks the sync "partial" but never blocks
products. The feed is read from a single page.

### Worked example 1 - flat JSON list

Response:

```json
[
  {"id": 101, "name": "Cotton Panjabi", "price": 1850, "description": "Soft cotton",
   "image_url": "https://cdn.example.com/101.jpg", "stock": 14, "category": "Men"}
]
```

Mapping (everything else defaults):

```json
{ "stock": "stock", "categories": "category" }
```

### Worked example 2 - nested envelope, cents, objects, variants

Response:

```json
{
  "data": {
    "items": [
      {
        "product_id": "p-7", "title": "Linen Shirt", "price_cents": 250000, "currency": "BDT",
        "sku": "LS-1", "brand": "Aarong", "link": "https://shop.example.com/p/p-7",
        "labels": "summer, cotton",
        "images": [{"url": "https://cdn.example.com/p-7.jpg"}],
        "collections": [
          {"id": "men", "label": "Men"},
          {"id": "shirts", "label": "Shirts", "parent": "men"}
        ],
        "specs": {"fabric": "Linen"},
        "modified": "2026-01-02T03:04:05Z",
        "options": [
          {"id": "m-red", "sku": "LS-1-M", "price_cents": 260000, "qty": 3,
           "attrs": {"size": "M", "color": "Red"}},
          {"id": "l-red", "sku": "LS-1-L", "qty": 0, "attrs": {"size": "L", "color": "Red"}}
        ]
      }
    ]
  }
}
```

Mapping:

```json
{
  "items_path": "data.items", "id": "product_id", "name": "title",
  "price": "price_cents", "price_divisor": 100, "currency": "currency",
  "sku": "sku", "brand": "brand", "url": "link", "tags": "labels",
  "images": "images[].url", "updated_at": "modified",
  "categories": "collections", "category_id": "id", "category_name": "label",
  "category_parent": "parent",
  "attributes": { "Fabric": "specs.fabric" },
  "variants": {
    "path": "options", "id": "id", "sku": "sku", "price": "price_cents",
    "stock": "qty", "options": "attrs"
  }
}
```

The `L` variant has no price, so it is sold at the product price (2500.00); the `M` variant costs 2600.00.

### Worked example 3 - arrays and name/value pairs

Response:

```json
{
  "result": { "products": [
    { "code": "A-9", "label": "Ceramic Mug",
      "prices": [{"amount": "12.50", "cur": "USD"}],
      "media": {"gallery": [{"src": "https://cdn.example.com/a9-1.jpg"}]},
      "inventory": {"available": 5, "status": "InStock"},
      "facets": [{"name": "Colour", "value": "Blue"}, {"name": "Material", "value": "Ceramic"}],
      "taxonomy": {"names": ["Kitchen", "Gifts"]} }
  ]}
}
```

Mapping (list index into `prices`, a wildcard for images, and a status text for availability):

```json
{
  "items_path": "result.products", "id": "code", "name": "label",
  "price": "prices.0.amount", "currency": "prices.0.cur",
  "images": "media.gallery[].src",
  "stock": "inventory.available", "in_stock": "inventory.status",
  "categories": "taxonomy.names"
}
```

### Worked example 4 - CSV

```csv
id,name,price,stock,tags,category
1,Mug,120.50,5,"kitchen, gift",Home
2,Cap,80,0,,Fashion
```

Integration: `response_format: "csv"`, mapping `{ "stock": "stock", "tags": "tags", "categories": "category" }`.
Defaults already read `id`, `name`, `price`, `description`, `image_url` columns.

### Worked example 5 - XML

```xml
<catalog>
  <product sku="X1"><id>9</id><name>Mug</name><price>10</price>
    <image_url>https://cdn.example.com/9.jpg</image_url></product>
  <product sku="X2"><id>10</id><name>Cap</name><price>7</price></product>
</catalog>
```

Integration: `response_format: "xml"`, mapping `{ "items_path": "catalog.product", "sku": "@sku" }`.

---

## 3. Pagination

Set `pagination` on the integration (omit or `{"type":"none"}` for a single response).

| `type` | Fields | Behaviour |
|--------|--------|-----------|
| `page` | `page_param` (default `page`), `size_param` (optional), `page_size` (default 100), `start_page` (0 or 1, default 1) | Requests page N, N+1, ... until an empty page |
| `offset` | `offset_param` (`offset`), `limit_param` (`limit`), `page_size` | Advances the offset by the number of items received |
| `cursor` | `cursor_param`, `next_cursor_path` (path in the response) | Sends the cursor from the previous response; stops when it is empty/absent |
| `next_url` | `next_url_path` (path in the response) and/or `link_header: true` | Follows a full or relative URL, or the `Link: <...>; rel="next"` header |

Common fields: `max_pages` (default 200, hard cap 1000) and `max_items` (default and hard cap 100,000).

Safety rules: a `next_url` must stay on the same scheme, host and port as `products_url`, otherwise
the read stops; every request passes the same SSRF checks as the first. A read also stops (and is
marked **incomplete**) on a repeated identical page, a repeated cursor, the page/item caps, the
300-second deadline, or an error on a later page (an error on the first page fails the sync).

**Complete vs partial.** Only a **complete** read may deactivate products that disappeared from the
feed, and only when at least one valid product was read. An empty, truncated, capped or failed read
never deactivates anything. The sync result says `complete: true|false`.

---

## 4. Syncing and scheduling

- **Manual:** `POST /api/v1/integrations/sync` (or the dashboard's "Sync now").
- **Automatic:** set `sync_interval_minutes` (5 to 1440) on the integration; `null` means manual only.
  Saving a new interval makes the first run due immediately. After each run the next run is
  scheduled `interval` later (plus up to 5% / 2 minutes of jitter). Consecutive failures double the
  delay (capped at 6 hours); a success resets it. A manual sync also resets the timer. The scheduler
  polls every 30 seconds and is safe with several backend replicas.
- **File import:** `POST /api/v1/products/import` (multipart: `file`, optional `mapping` JSON,
  optional `format`, optional `replace=true`). Same mapping and storage path as a sync; it never
  deactivates products unless `replace=true`. Maximum file size 10 MB (`MAX_IMPORT_BYTES`).
- **History:** `GET /api/v1/integrations/sync-runs?limit=20&kind=products|orders` lists attempts with
  `kind`, `trigger` (`manual`, `scheduled`, `import`, `webhook`), `status` (`success`, `partial`,
  `failed`), counts and error text.
- **One at a time:** a second sync of the same tenant (and kind) while one is running is refused with
  `409 "A sync is already running"`; the scheduler simply skips that tenant.

Sync result counts: `created`, `updated`, `skipped` (invalid, duplicate, or reserved ids),
`deactivated`, `categories`, `variants`, `pages`, `complete`.

Values synced from your store (including price and stock) are overwritten on the next sync, even
if an admin edited them in HaqPlus.

---

## 5. Easy setup: preview and AI-suggested mapping

Both calls take an **unsaved** configuration, read only the first page, and never write products.

`POST /api/v1/integrations/preview` with
`{ "products_url", "auth_header_name", "auth_token" | "use_saved_token": true, "response_format",
"pagination", "mapping", "categories_url" }` returns the HTTP status, a masked and truncated sample
of the first two raw items, the number of items detected, the first 10 normalised products
(with variants, categories and stock), per-field coverage (`present` of `total`) and warnings. Typical
warnings: price missing or not numeric, prices that look like cents (set `price_divisor`), duplicate
ids, and "no product list at items_path" with the list paths it did find.

`POST /api/v1/integrations/suggest-mapping` takes the same body, sends a redacted excerpt of the
response to the configured AI model, and returns a proposed `mapping` and `pagination`, the preview
of applying it, example values per field, and a `confidence` of `high`, `medium` or `low`. The
confidence is computed from how many sample items normalise successfully, not from the model.
Fields whose paths do not exist in the sample are removed. Nothing is saved: review the result,
then save it with `PUT /api/v1/integrations`. The endpoint returns 503 when the server has no AI key.

---

## 6. Orders: what HaqPlus sends you

When a customer confirms an order, HaqPlus `POST`s JSON to `orders_url`:

```
POST {orders_url}
Content-Type: application/json
{your auth header}: {your token}
Idempotency-Key: 6b1f3f1e-8f0a-4f43-9a2c-0c2f5e7d9b11
```

```json
{
  "reference": "6b1f3f1e-8f0a-4f43-9a2c-0c2f5e7d9b11",
  "customer": {"name": "Rahim", "phone": "01712345678", "address": "House 1, Road 2, Dhaka"},
  "items": [
    {"product_id": "p-7", "name": "Linen Shirt", "quantity": 2, "unit_price": "2600.00",
     "variant_id": "m-red", "variant_label": "size: M, color: Red"}
  ],
  "total": "5200.00",
  "currency": "BDT"
}
```

- `reference` equals the `Idempotency-Key`; it is a UUID generated once per order.
- `total` is what the customer was shown. When your `validate_url` reported a delivery charge
  (section 7), the payload also carries `"subtotal": "5200.00"` (items only) and
  `"shipping": {"amount": "60.00"}`, and `total` is the **grand total** (`subtotal` + delivery,
  e.g. `"5260.00"`). Without a reported delivery charge these two fields are omitted and `total`
  is the items total, exactly as before.
- `items[].product_id` is **your** product id from the feed. `variant_id` (your variant id) and
  `variant_label` are present only when the customer chose a variant; otherwise they are omitted.
- Money amounts are strings with two decimals. `unit_price` is the price HaqPlus stored from your
  feed (the variant's price if it has one), never a value typed by the customer or the AI.
- Treat `Idempotency-Key` as authoritative: the same key can arrive more than once (retries); return
  the same result and do not create a second order.

**Your response.**

- `2xx` with a JSON object: the order is `confirmed`. HaqPlus stores your order reference from the
  first present top-level key among `order_id`, `orderId`, `id` (converted to text, 200 chars max).
  **This is the order number the assistant tells the customer** (and the widget shows as "Order
  number"); HaqPlus' own `reference` is kept as a secondary identifier. Return the number your
  shop shows its customers (e.g. `1014`). Customers may also ask about an order by that number.
  A `2xx` with an empty or non-JSON body is also accepted (no reference is stored).
- `409` with a **correction**: if the JSON body carries a different `shipping` (`{"amount": "130.00"}`),
  `total` or `items[]` price/stock figures (same shape as the `validate_url` reply) than the order
  we sent, HaqPlus treats it like a failed verification: nothing is stored on our side, the customer
  is told the new total and must confirm a fresh summary. Return `409` this way only when you did
  **not** create the order. A `409` without such figures (for example "duplicate order") is a
  normal permanent rejection (next item).
- `4xx`: the order is rejected, marked `failed` with `failure_kind = "permanent"` and **never**
  retried automatically. If the body is JSON, HaqPlus keeps a short plain-text reason from the first
  present key of `message`, `error`, `detail`, `reason` (text only, tags and control characters
  removed, at most 300 characters) and stores it in `failure_reason`, for example
  `Store rejected the order (HTTP 422): Delivery area not served`. Exceptions: `408`, `425` and `429`
  are treated like a temporary failure (below).
- `5xx`, `408/425/429`, timeouts and connection errors: temporary. HaqPlus makes up to 3 attempts in
  a row with the same `Idempotency-Key`; if all fail, the order is marked `failed` with
  `failure_kind = "retryable"` and is retried automatically (see "Retries" below).
  An order left `pending` for more than 60 seconds (for example by a server restart mid-push) is
  pushed again with the same key if that confirmation is replayed.
- Answer within 10 seconds. Redirects are not followed.
- Your order id (`order_id`/`orderId`/`id`) must be unique per HaqPlus tenant. If you return an id
  that another order of the tenant already has, the order stays `confirmed` but without a stored id.

### Retries

Failed retryable pushes are re-sent by a background job with the **same `Idempotency-Key`** and the
same body, so your system must treat repeats as the same order. Backoff after the first failed
attempt: 1 minute, 5 minutes, 30 minutes, 2 hours, 6 hours (the first push plus up to 5 automatic
retries; `push_attempts` counts all of them, `next_push_at` shows the next one, and is `null` once
the retries are used up). Permanent (4xx) failures are never retried automatically. Nothing is
retried while the tenant is suspended or its store connection is removed. When a retry succeeds the
order becomes `confirmed` with your reference; the chat conversation is not touched. Staff can also
retry any `failed` order by hand: `POST /api/v1/orders/{id}/retry-push` (tenant) or
`POST /api/v1/admin/orders/{id}/retry-push` (admin, audited as `order.retry_push`); both return the
updated order and answer `409` for an order that is not `failed`. A retry needs the customer's
details; if they were erased (see "Privacy") the order is marked permanently failed.

---

## 7. Live order verification (`validate_url`)

Optional. When the integration has a `validate_url`, HaqPlus asks your store to confirm price and
availability **after** the customer has confirmed the summary and **before** the order is created or
sent to `orders_url`. Without `validate_url` nothing changes.

`POST validate_url` (same auth header, `Idempotency-Key: verify-<order reference>`):

```json
{
  "reference": "6b1f3f1e-8f0a-4f43-9a2c-0c2f5e7d9b11",
  "items": [{"product_id": "p-7", "name": "Linen Shirt", "quantity": 2, "unit_price": "2600.00",
             "variant_id": "m-red", "variant_label": "size: M, color: Red"}],
  "total": "5200.00",
  "currency": "BDT"
}
```

The same call is made **twice**: once with `Idempotency-Key: quote-<order reference>` when the
assistant prepares the order summary (so the customer sees current availability and the delivery
charge before confirming) and once with `verify-<order reference>` right before the order is
placed. Both are read-only; do not create anything in your shop for either. When your last reply
included a delivery charge, the confirm-time request also carries `"subtotal"` and
`"shipping": {"amount": "60.00"}` and `total` is the grand total the customer confirmed.

Both requests also carry `"customer": {"name": "Rahim", "phone": "01712345678", "address": "House 1,
Road 2, Dhaka"}` (the same details later sent to `orders_url`), so you can price delivery for the
customer's area and refuse areas you do not serve. Treat them as personal data: use them only to
answer this request. HaqPlus never logs them. Reply `200` with:

```json
{"ok": true,
 "message": "optional text shown when ok is false",
 "items": [{"product_id": "p-7", "variant_id": "m-red", "unit_price": "2750.00",
            "available_quantity": 1, "in_stock": true}]}
```

`ok` must be a boolean. Every `items[]` field except `product_id` is optional; ids are YOUR ids.

**Delivery charge (optional, additive).** Add `shipping` and/or `total` to the reply:

```json
{"ok": true,
 "shipping": {"amount": "60.00", "label": "Delivery (Inside Dhaka)"},
 "total": "5260.00"}
```

`shipping.amount` is a decimal string (`label` is optional plain text, 100 chars max); `total` is the
grand total including delivery. If you send only `total` and it is higher than the items subtotal,
the difference is treated as the delivery charge. The assistant then shows the customer the items,
subtotal, delivery (with your label) and grand total. Without `shipping`/`total`, nothing changes.
If the quote call fails at summary time, the assistant shows the items subtotal and tells the customer
that delivery is calculated by your store (it never invents a charge). Amounts always come from your
reply or from the catalog, never from the AI.

- `ok: false`, **or** a `unit_price` different from the one we sent, **or** `in_stock: false` /
  `available_quantity` lower than the quantity requested, **or** a delivery charge / grand total
  different from what the customer was shown (including a charge when none was shown): the order is
  NOT placed and the failure carries the new total. HaqPlus updates
  its copy of those items (price, stock quantity, in-stock flag only, from the numbers you sent) and
  tells the assistant `VALIDATION_FAILED` with your reason and what changed. The assistant tells the
  customer the new price/availability and may propose again; the customer must confirm the NEW
  summary.
- A `422`, `409` or `400` reply is treated like `ok: false` (your `message`/`error`/`detail`/`reason`
  text is used). Any other `4xx`, a `5xx`, a timeout, invalid JSON or a missing `ok` is an
  **outage**: nothing is placed and the assistant says it could not verify right now and offers to
  try again shortly. HaqPlus never silently confirms an order it could not verify.

---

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

---

## 9. Order history and status feed

HaqPlus can import your orders (history and later status changes) so the assistant can answer
"where is my order?" and the dashboard shows fulfilment. It reads `orders_sync_url` like the product
feed: same authentication, `response_format`, redirects/size rules and pagination model.

Integration fields (all part of `PUT /api/v1/integrations`, which is a **full replace**: fields you
leave out are cleared): `orders_sync_url`, `orders_mapping` (required with the URL),
`orders_pagination`, `orders_sync_interval_minutes` (5 to 1440, `null` = manual), and
`orders_updated_since_param`. When that parameter name is set and a previous COMPLETE sync exists,
HaqPlus adds it to the URL with the previous sync's start time in ISO-8601 UTC (for example
`?updated_since=2026-03-01T10:00:00Z`), so you can return only changed orders. An incomplete read
does not advance that time. Responses expose `last_orders_sync_at`, `last_orders_sync_error`,
`next_orders_sync_at`, `orders_sync_failure_count` (same scheduling, jitter and failure backoff as
products). Run it with `POST /api/v1/integrations/orders/sync` (admin:
`POST /api/v1/admin/tenants/{id}/integration/orders/sync`, audited) which returns
`{"created","updated","skipped","pages","complete"}`; runs appear in sync-runs with `kind: "orders"`.
`POST /api/v1/integrations/orders/preview` (admin: `.../integration/orders/preview`) takes
`{orders_sync_url, auth_header_name, auth_token | use_saved_token, response_format, orders_pagination,
mapping}`, reads the first page and returns parsed orders, field coverage and warnings without
writing anything; contact details in the sample and parsed orders are masked.

### The orders mapping

Same path syntax as the products mapping (dots, indexes, `[]`). Unknown keys are rejected.

| Key | Meaning |
|-----|---------|
| `items_path` | Path to the list of orders in the response (`""` = the response itself) |
| `id` | Your order id / number (required, unique per tenant) |
| `reference` | Optional. Path to the `reference` we sent when pushing a chat order (see below) |
| `status`, `payment_status` | Paths to your status texts |
| `total`, `currency`, `default_currency`, `price_divisor` | Total (default path `total`; summed from items when absent), currency path, fallback code (default `BDT`), divide amounts (also item prices) by this, e.g. `100` for cents |
| `created_at`, `updated_at` | Timestamps (ISO-8601 or Unix seconds/milliseconds) |
| `customer_name`, `customer_phone`, `customer_email` | Contact paths |
| `shipping_address` | A path to text, a list, or an object (flattened to one text line; the object is kept too) |
| `tracking_number`, `tracking_url` | Delivery tracking |
| `items` | `{path, product_id, name, quantity, unit_price, variant_id, variant_label}`; paths are relative to each item (defaults `name`, `quantity`, `price`) |
| `status_map` | Your status text (case-insensitive) to one of `unfulfilled`, `processing`, `shipped`, `delivered`, `cancelled`, `returned` |
| `payment_status_map` | Your payment text to `unpaid`, `paid`, `partially_paid`, `refunded` |

Status handling: the raw text is always kept as `external_status_text`. A value found in the map
(or already one of our own names) is used; any other value becomes `processing` (fulfilment) or
`unpaid` (payment); nothing crashes. A field the payload does not carry never overwrites what we
have, so a partial `order.updated` event is fine. A **new** order needs a total or items to be
created. Imported orders get placement status `confirmed` (`cancelled` when fulfilment is
`cancelled`). Items replace the stored item list; at most 200 items per order.

**Worked example 1 - nested envelope, cents, object address.**

```json
{"data": {"orders": [{
  "number": "A-1001", "status": "Dispatched", "payment": "PAID", "total_cents": 90000,
  "currency": "BDT", "created": "2026-03-01T10:00:00Z",
  "customer": {"name": "Rahim Uddin", "phone": "+8801712345678", "email": "rahim@example.com"},
  "ship": {"line1": "House 1, Road 2", "city": "Dhaka", "zip": "1207"},
  "tracking": {"number": "TRK123", "url": "https://track.example.com/TRK123"},
  "lines": [{"sku_id": "p-7", "title": "Linen Shirt", "qty": 2, "price_cents": 45000}]}]}}
```

```json
{"items_path": "data.orders", "id": "number", "status": "status", "payment_status": "payment",
 "total": "total_cents", "price_divisor": 100, "currency": "currency", "created_at": "created",
 "customer_name": "customer.name", "customer_phone": "customer.phone", "customer_email": "customer.email",
 "shipping_address": "ship", "tracking_number": "tracking.number", "tracking_url": "tracking.url",
 "items": {"path": "lines", "product_id": "sku_id", "name": "title", "quantity": "qty", "unit_price": "price_cents"},
 "status_map": {"Pending": "processing", "Dispatched": "shipped", "Delivered": "delivered", "Cancelled": "cancelled"},
 "payment_status_map": {"PAID": "paid", "COD": "unpaid"}}
```

**Worked example 2 - flat list, decimal totals, your own status words, incremental reads.**

```json
[{"id": 5521, "state": "on_the_way", "paid": "yes", "grand_total": "1250.50",
  "phone": "01711000222", "address": "Flat 4B, Dhanmondi, Dhaka",
  "updated_at": 1772359200, "products": [{"id": 12, "name": "Mug", "quantity": 1, "price": "1250.50"}]}]
```

```json
{"items_path": "", "id": "id", "status": "state", "payment_status": "paid", "total": "grand_total",
 "customer_phone": "phone", "shipping_address": "address", "updated_at": "updated_at",
 "items": {"path": "products", "product_id": "id"},
 "status_map": {"on_the_way": "shipped", "done": "delivered"}, "payment_status_map": {"yes": "paid", "no": "unpaid"}}
```

with `"orders_updated_since_param": "updated_since"` the second sync calls `...?updated_since=2026-03-02T09:00:00Z`.

### Orders placed by the chat assistant

One order, one row. An order the assistant pushed is matched to your feed row by **your order id** (the
`order_id`/`orderId`/`id` you returned) or, if you never returned one, by the `reference` we sent
(map it with `reference`). The existing row is updated (status, tracking, ...); its `source` stays
`chat`. Imported-only orders have `source: "store"`.

### Authoritative totals

The store's `total` from the feed or a webhook is authoritative and replaces the stored total. For an
order placed in chat, HaqPlus also keeps `quoted_total` (the total the customer was shown in chat) the
first time the store's total differs, and `shipping_amount` (the delivery charge the store reported
while the order was placed, `null` when none). Both are exposed so staff can see the difference; the
store's figure is never silently changed back.

### Order API fields (tenant `GET /api/v1/orders`, admin `GET /api/v1/admin/orders`)

Filters: `status`, `fulfillment_status`, `payment_status`, `source` (`chat` | `store`) (admin also
`tenant_id`, `search`, `date_from`, `date_to`; search matches an order number, a phone number or an
email exactly). Fields: `status` (our placement lifecycle: pending/confirmed/failed/cancelled),
`fulfillment_status`, `payment_status`, `source`, `external_status_text`, `tracking_number`,
`tracking_url`, `store_created_at`, `store_updated_at`, `failure_reason`, `failure_kind`,
`push_attempts`, `next_push_at`, `pii_erased_at`, `shipping_amount` and `quoted_total` (both
nullable decimals, see "Authoritative totals") and the contact fields below. Analytics summary
adds `orders_by_fulfillment` and `unfulfilled_over_48h` (confirmed orders still unfulfilled or
processing after 48 hours).

---

## 10. Customer order lookup in chat and privacy

**What customers can ask.** The assistant has two tools. `list_my_orders` and `lookup_order` answer
"where is my order?" only from real data: reference, order number, status, fulfilment, payment,
item names and quantities, total, tracking number/URL and a **masked** address tail. They never
return the customer's name, phone, email or full address, and never the order ids used internally.

**Who may see what.**

- An order placed **through this chat** by the same browser (`customer_ref`) is shown without proof.
- Any other order (imported, or placed elsewhere) needs the **phone or email used on it**. The
  customer states it; the assistant passes exactly that to the tool. HaqPlus compares keyed hashes in
  constant time. Phones are normalised (`+880`, `880`, `00880`, leading `0` or a bare 10-digit
  number are the same Bangladesh number); emails are trimmed and lower-cased. A verified phone or
  email stays verified for the rest of that conversation and unlocks only orders matching it, in
  that tenant.
- "Order not found" and "details did not match" produce the identical reply (`I couldn't match
  those details.`), and asking for an order without giving proof always gets the same request for
  a phone or email, so order numbers cannot be enumerated.
- Five failed verifications lock order lookups for the rest of that conversation (server-side
  counter; the model cannot reset or set it). Lookups are also rate limited per customer
  (`ORDER_LOOKUP_RATE_LIMIT_PER_MINUTE`, default 20) and per tenant
  (`ORDER_LOOKUP_TENANT_RATE_LIMIT_PER_MINUTE`, default 120). Orders placed in the chat remain
  visible when locked.
- Long-term memory is never used as proof, and the assistant is told not to store phone numbers,
  emails or order numbers there.

**Contact data at rest.** Name, phone, email and shipping address are encrypted with the platform
key; lookup uses separate keyed hashes derived from it. They are never logged or written to audit
details. The business owner's API returns full contact details for their own tenant
(`customer_name`, `customer_phone`, `customer_email`, `shipping_address`). Admin list/detail
responses return them **masked** (`01*******78`, `a***@example.com`, `R*** U***`, address cut after
12 characters, `contact_masked: true`). `GET /api/v1/admin/orders/{id}/pii` returns the decrypted
values (plus the structured address when the store sent an object) and writes the audit action
`order.pii_view` (without the values).

**Retention and erasure.** `pii_retention_days` (30 to 3650, `null` = keep) on the tenant is set by
the platform admin (`PATCH /api/v1/admin/tenants/{id}`, audited). A daily job erases the contact
details and hashes of orders older than that (by the store's order date when known) and sets
`pii_erased_at`; the sale itself stays. Orders imported already past retention are stored without
contact details, and a later feed never restores erased details. To erase one customer on request:
`POST /api/v1/admin/tenants/{id}/erase-customer-data` with exactly one of `{"phone": "..."}`,
`{"email": "..."}` or `{"customer_ref": "..."}` returns `{orders_erased, conversations_cleared,
memories_removed}`; it also clears the verified-lookup state, the conversation checkpoints and the
long-term memories of that customer (best effort for the agent store) and is audited as
`customer.erase` without the identifier.

---

## 11. Not yet available

WooCommerce and Shopify connectors, and attaching product-image changes to webhooks, are not part
of this version: images of changed products are re-embedded by the next sync or the background
indexer.
