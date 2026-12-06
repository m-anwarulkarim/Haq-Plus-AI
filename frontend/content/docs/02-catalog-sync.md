# 2. Product & Category Feed Sync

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
