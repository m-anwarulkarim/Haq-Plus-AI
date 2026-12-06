# Merchant Admin AI Suite APIs

Every store tenant with **`merchant_ai_enabled = true`** gets 8 stateless, server-to-server AI endpoints under `/api/v1/merchant-ai/*` that work with **any e-commerce stack** (SvelteKit, Next.js, WordPress/WooCommerce, Laravel, PHP, Shopify custom apps, or mobile apps).

> **Authentication:** All endpoints require your server-side Secret Key:
> `Authorization: Bearer sk_...`
> Never call `/api/v1/merchant-ai/*` directly from public browser JavaScript—route calls through your store's authenticated admin backend.

---

## Stateless Zero-Disk Architecture

HaqPlus processes images and text **entirely in RAM** and returns structured JSON (plus Base64 WebP image bytes for background cleanup). Your store saves the returned image and fields into its own storage (Cloudflare R2, AWS S3, WordPress Media Library, or local `/uploads`), keeping VPS disk usage at **0 bytes** regardless of how many stores connect.

---

## 1. One-Photo Auto Product Listing + Studio Background Cleanup

`POST /api/v1/merchant-ai/product-from-photo` (`multipart/form-data`)

Upload a single raw phone/camera photo of a product. In parallel, HaqPlus:
1. Removes the cluttered background via local ONNX salient-object segmentation (`studio_white` with soft studio contact shadow, `transparent` PNG/WebP alpha, or `keep_original`) and encodes an optimized `.webp`.
2. Uses multimodal vision AI to generate persuasive **Bangla (`title_bn`, `description_bn`)** and **English (`title_en`, `description_en`)** copy, URL `slug`, matched store category, specifications, and SEO meta tags.

### Form Fields
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `image` | `File` | *(required if no `image_url`)* | Raw JPG/PNG/WebP product photo (max 8 MB) |
| `image_url` | `string` | optional | Public HTTPS image URL instead of file upload |
| `background_mode` | `string` | `"studio_white"` | `"studio_white"`, `"transparent"`, or `"keep_original"` |
| `categories_json` | `string` | `"[]"` | JSON array of your store's existing category names so AI picks an exact match |
| `hint` | `string` | optional | Optional merchant note (e.g. `"100% cotton, 40-44 size, price 1450"`) |
| `store_name` | `string` | tenant name | Optional brand/store name for SEO title suffix |

### Example (cURL)
```bash
curl -X POST "https://ai.kaziai.tech/api/v1/merchant-ai/product-from-photo" \
  -H "Authorization: Bearer sk_your_secret_key" \
  -F "image=@panjabi.jpg" \
  -F "background_mode=studio_white" \
  -F 'categories_json=["Panjabi","Shirt","T-Shirt"]' \
  -F "hint=প্রিমিয়াম কটন এমব্রয়ডারি পাঞ্জাবি"
```

### Example (PHP / WordPress / Laravel)
```php
$ch = curl_init('https://ai.kaziai.tech/api/v1/merchant-ai/product-from-photo');
curl_setopt_array($ch, [
  CURLOPT_POST => true,
  CURLOPT_RETURNTRANSFER => true,
  CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . $haqplusSecretKey],
  CURLOPT_POSTFIELDS => [
    'image' => new CURLFile($_FILES['photo']['tmp_name'], $_FILES['photo']['type'], $_FILES['photo']['name']),
    'background_mode' => 'studio_white',
    'categories_json' => json_encode(['Panjabi', 'Winter Collection']),
  ],
]);
$result = json_decode(curl_exec($ch), true);
$webpBinary = base64_decode($result['cleaned_image']['base64']);
file_put_contents(__DIR__ . '/uploads/' . $result['slug'] . '.webp', $webpBinary);
```

### Response Shape
```json
{
  "title_bn": "প্রিমিয়াম কটন এমব্রয়ডারি পাঞ্জাবি",
  "title_en": "Premium Cotton Embroidered Panjabi",
  "title_bilingual": "প্রিমিয়াম কটন এমব্রয়ডারি পাঞ্জাবি | Premium Cotton Embroidered Panjabi",
  "slug": "premium-cotton-embroidered-panjabi",
  "short_description_bn": "আরামদায়ক ১০০% সুতি কাপড়ে নিখুঁত এমব্রয়ডারি ডিজাইনের প্রিমিয়াম পাঞ্জাবি।",
  "description_bn": "• উন্নতমানের নরম সুতি কাপড়...\n• নিখুঁত কলার ও চেস্ট এমব্রয়ডারি...",
  "description_en": "• Breathable pure cotton fabric...\n• Intricate collar and chest embroidery...",
  "matched_category": "Panjabi",
  "detected_brand": "",
  "urgency_message_bn": "সীমিত স্টক — স্টক শেষ হওয়ার আগেই অর্ডার করুন!",
  "specifications": [
    { "name": "ফ্যাব্রিক (Fabric)", "value": "প্রিমিয়াম সুতি (Cotton)" }
  ],
  "seo": {
    "meta_title": "প্রিমিয়াম কটন এমব্রয়ডারি পাঞ্জাবি | Store",
    "meta_description": "সেরা দামে প্রিমিয়াম কটন এমব্রয়ডারি পাঞ্জাবি কিনুন...",
    "keywords": ["panjabi", "পাঞ্জাবি", "cotton panjabi bd"],
    "tags": ["Panjabi", "Eid Collection"]
  },
  "cleaned_image": {
    "base64": "UklGR...",
    "mime_type": "image/webp",
    "width": 1200,
    "height": 1200,
    "background_mode": "studio_white"
  }
}
```

---

## 2. Paste-to-Order Smart Parser

`POST /api/v1/merchant-ai/parse-order` (`application/json`)

Parses messy Facebook Page / WhatsApp / Messenger Bangla or Banglish order chats into normalized fields and matches items against your catalog.

```json
{
  "text": "ভাই আমাকে ২টা কালো পাঞ্জাবি XL দিবেন, নাম রাকিব হাসান, মিরপুর ১০ ঢাকা, 01712-345678",
  "catalog": [
    { "id": "prod_1", "name": "প্রিমিয়াম কালো পাঞ্জাবি", "price": 1450 }
  ]
}
```
Returns `customer_name`, 11-digit `customer_phone`, `alt_phone`, `shipping_address`, `delivery_area` (`"inside_dhaka"` | `"outside_dhaka"`), matched `items[]`, and `order_note`.

---

## 3. 1-Click Landing Page & Facebook Boost Ad Copy

`POST /api/v1/merchant-ai/landing-copy` (`application/json`)

```json
{
  "data": {
    "product_name": "অর্গানিক কালোজিরা মধু ১ কেজি",
    "price": 1250,
    "compare_price": 1600,
    "description": "খাঁটি প্রাকৃতিক কালোজিরা ফুলের মধু",
    "template_style": "style1"
  }
}
```
Returns `headline`, `subheadline`, `offer_badge`, `urgency_text`, 4 `bullet_points`, `trust_box_1_title/desc`, `trust_box_2_title/desc`, 4 `faqs`, and 3 ready-to-post `fb_ad_copies` (Problem-Solution, Offer/Urgency, Social Proof).

---

## 4. COD Fake Order & Return Risk Analyzer

`POST /api/v1/merchant-ai/order-risk` (`application/json`)

Pass `{ "data": { "customer_name": "...", "customer_phone": "...", "shipping_address": "...", "total": 4500, "items_count": 3, "courier_history": {} } }`.
Returns `risk_level` (`"low"` | `"medium"` | `"high"`), `risk_score` (`0-100`), `badge_label_bn`, `reasons_bn[]`, `recommended_action_bn`, and a 1-click `whatsapp_confirmation_message_bn`.

---

## 5. Incomplete Checkout Recovery Pitch

`POST /api/v1/merchant-ai/recovery-pitch` (`application/json`)

Pass `{ "data": { "customer_name": "...", "shipping_address": "...", "cart_items": [...], "cart_total": 1450 } }`.
Returns `whatsapp_message_bn`, concise `sms_text_bn`, and `call_script_bn`.

---

## 6. Daily AI Business Briefing

`POST /api/v1/merchant-ai/business-brief` (`application/json`)

Pass aggregated store stats (`today_orders`, `today_revenue`, `pending_orders`, `incomplete_orders`, `low_stock_products`, `top_products`).
Returns `greeting_headline_bn`, `executive_summary_bn`, `action_items_bn[]`, and `marketing_tip_bn`.

---

## 7. Smart Customer Review Reply

`POST /api/v1/merchant-ai/review-reply` (`application/json`)

Pass `{ "data": { "customer_name": "...", "rating": 5, "comment": "...", "product_name": "..." } }`.
Returns `reply_bn` and `tone`.

---

## 8. Admin Store Manager Copilot

`POST /api/v1/merchant-ai/copilot` (`application/json`)

Pass `{ "data": { "question": "আজকের সেলস বাড়াতে একটা ফেসবুক পোস্ট লিখে দাও", "store_snapshot": { ... }, "history": [] } }`.
Returns `answer_bn` and follow-up `suggested_prompts_bn[]`.
