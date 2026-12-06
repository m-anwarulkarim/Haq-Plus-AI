# 3. AI Shopping Chat, Orders & Privacy

Embed the storefront chat widget before `</body>`:

```html
<script
  src="https://ai.kaziai.tech/widget.js"
  data-public-key="pk_your_public_key"
  data-api-url="https://ai.kaziai.tech"
  async
></script>
```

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
