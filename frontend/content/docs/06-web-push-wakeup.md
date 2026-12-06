# 6. Web Push Instant Call Wakeup (Zero Firebase)

When `web_push_enabled` is turned on for a tenant, HaqPlus uses the standard **W3C Web Push (RFC 8291 `aes128gcm`) + VAPID (RFC 8292 `ES256`)** protocol to wake up locked mobile and desktop browsers within ~1 second — **with zero Firebase account, zero Google API keys, and zero per-tenant key setup.**

One platform-wide VAPID key pair on the HaqPlus server powers every connected store tenant automatically, while keeping subscriptions strictly isolated by `tenant_id`.

---

## What Web Push Enables

1. **Admin Wakeup (Admin Panel Tab Closed):**
   - A store admin clicks **"Enable Call Push"** once in their admin navbar.
   - Even if they close the browser tab or lock their Android phone, a new customer call triggers a high-urgency push notification (`📞 ইনকামিং কল — [রিসিভ করুন]`). Tapping it opens `/admin?accept_call=<call_id>` and connects the voice call immediately.
2. **Customer Callback Wakeup (Customer Left the Website):**
   - When a customer allows notifications while calling, their subscription is linked to their `visitor_id`.
   - Even after the customer closes your website and locks their phone, Call History shows **`🔔 পুশ কল দিন`** (`visitor_has_push: true`). Clicking it wakes their phone with vibration and `[📞 রিসিভ করুন] [✖ কেটে দিন]` buttons — tapping **রিসিভ করুন** opens your store with `?accept_call=<call_id>` and connects the voice call!

---

## 2-Step Setup for Any Storefront

*(Note: Stores built on the official HaqPlus SvelteKit storefront template already include everything below out of the box — zero manual setup required.)*

### Step 1: Host `haqplus-push-sw.js` at Your Store Root
Browsers require a Service Worker script to be served from the same origin as the store (`https://yourstore.com/haqplus-push-sw.js`). Download the ready-made script directly from:

```
GET https://ai.kaziai.tech/api/v1/push/haqplus-push-sw.js
```

Place `haqplus-push-sw.js` in your storefront's static/public root so `https://yourstore.com/haqplus-push-sw.js` returns `200 OK` with `Content-Type: application/javascript`.

### Step 2: Subscribe the Browser with `vapid_public_key`

1. Fetch the public VAPID key (`GET /api/v1/push/config` with `X-Public-Key: pk_...` for visitors, or `Authorization: Bearer sk_...` via your backend proxy for admins):
   ```json
   {
     "enabled": true,
     "live_call_enabled": true,
     "vapid_public_key": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFg..."
   }
   ```
2. Register the Service Worker and subscribe via the browser's `PushManager`:
   ```ts
   function urlBase64ToUint8Array(base64String: string): Uint8Array {
     const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
     const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
     const raw = atob(base64);
     return Uint8Array.from(raw, (c) => c.charCodeAt(0));
   }

   const reg = await navigator.serviceWorker.register("/haqplus-push-sw.js");
   const sub = await reg.pushManager.subscribe({
     userVisibleOnly: true,
     applicationServerKey: urlBase64ToUint8Array(vapidPublicKey),
   });
   const json = sub.toJSON();

   await fetch("https://ai.kaziai.tech/api/v1/push/subscribe", {
     method: "POST",
     headers: {
       "Content-Type": "application/json",
       "X-Public-Key": publicKey, // or proxy with Bearer sk_... for admin role
     },
     body: JSON.stringify({
       endpoint: json.endpoint,
       keys: json.keys,
       visitor_id: visitorId, // required for visitor role; omit for admin role
     }),
   });
   ```
3. **Security on Admin Logout:** When a store admin logs out, send `POST /api/v1/push/unsubscribe` with `{ "endpoint": json.endpoint }` so that browser stops receiving admin call alerts immediately.

---

## Handling `?accept_call=<call_id>` on Wakeup

When a user taps **`📞 রিসিভ করুন`** on the OS notification:
- **Customer (`/?accept_call=<call_id>`):** Detect `accept_call` in the URL query string, open the incoming callback card immediately, and call `POST /api/v1/calls/visitor/{call_id}/accept` when they tap the audio-unlock accept button.
- **Store Admin (`/admin?accept_call=<call_id>`):** Detect `accept_call` in `/admin` and highlight/accept that incoming call session via `POST /api/v1/calls/{call_id}/accept`.

*(Expired or uninstalled browser endpoints returning HTTP `404` or `410` from Google/Mozilla/Apple push gateways are pruned automatically by HaqPlus.)*
