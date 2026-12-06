# 5. Live Voice Calling & Admin Callback (LiveKit)

When `live_call_enabled` is turned on for a tenant, storefront visitors can place **free browser-to-admin WebRTC voice calls** without needing SIM balance, and store admins can **call online or push-subscribed visitors back** directly from Call History.

---

## Architecture & Call Lifecycle

1. **Real Admin Presence (`20s` heartbeat):**
   - Your store's admin panel polls `GET /api/v1/calls/incoming` every `2.5–3s` through your server-side proxy (`Authorization: Bearer sk_...`).
   - If no admin panel is open (and no admin Web Push subscription is registered), `POST /api/v1/calls/start` returns `503 ADMIN_OFFLINE` immediately — customers never hear a fake ringtone when nobody is available, and the attempt is logged as `missed` in Call History.
2. **Delivery-Confirmed Ringback (`calling` → `ringing`):**
   - A new customer call starts in `status: "calling"`.
   - Only when the admin panel polls `/calls/incoming` (or when an Admin Web Push notification is delivered) does the status promote to `"ringing"` — triggering the telecom `440Hz + 480Hz` *"toot... toot..."* ringback tone on the customer's browser.
3. **Ghost-Call & Busy-Line Protection:**
   - Callers send a heartbeat via `GET /api/v1/calls/{call_id}/status` every `1.8s` and fire a `keepalive: true` `POST /api/v1/calls/{call_id}/cancel` on `pagehide` / `beforeunload`. Abandoned calls expire automatically within `10s`.
   - If the store admin is already talking on an active call, a second caller receives `409 ADMIN_BUSY` cleanly instead of waiting on a phantom ring.
4. **Admin-to-Visitor Live Callback (`outbound`):**
   - Each caller browser generates a persistent `visitor_id` (`localStorage`) and polls `GET /api/v1/calls/visitor/poll?visitor_id=...` for 30 minutes after interacting with the call widget.
   - In Call History, each record exposes `visitor_online: true|false` and `visitor_has_push: true|false`.
   - Clicking **Call Back** posts `POST /api/v1/calls/callback` — ringing the customer's open website tab immediately (and waking their locked phone via Web Push if they closed the tab!).

---

## Storefront Endpoints (`X-Public-Key: pk_...`)

### Start a Call
`POST /api/v1/calls/start`

```json
{
  "caller_name": "Tanvir Ahmed",
  "caller_phone": "01712345678",
  "caller_page_url": "https://shop.example.com/products/cotton-panjabi",
  "caller_orders_count": 0,
  "visitor_id": "v_9f8a7b6c5d4e3f2a"
}
```

**Responses:**
- `201 Created`: `{ "call_id": "...", "room_name": "...", "livekit_url": "wss://rtc.haqplus.com", "token": "<jwt>", "status": "calling", "queue_position": 1, "admin_online": true }`
- `503 Service Unavailable` (`{"detail": "ADMIN_OFFLINE"}`): No admin online or reachable via push (logged as `missed`).
- `409 Conflict` (`{"detail": "ADMIN_BUSY"}`): Admin is currently on another active voice call.
- `403 Forbidden` (`{"detail": "LIVE_CALL_DISABLED"}`): Feature is turned off for this tenant.

### Poll Call Status / Heartbeat & Cancel
- `GET /api/v1/calls/{call_id}/status` → returns `{ "call_id", "status": "calling|ringing|active|rejected|missed|ended", "duration_sec", ... }` and refreshes the caller heartbeat.
- `POST /api/v1/calls/{call_id}/cancel` → hangs up or cancels an active/ringing call (`keepalive: true` recommended on tab unload).

### Visitor Callback Polling & Accept / Reject
- `GET /api/v1/calls/visitor/poll?visitor_id=v_...&page_url=...` → refreshes visitor online status and returns `{ "live_call_enabled": true, "web_push_enabled": true, "vapid_public_key": "B...", "incoming_call": { ... } | null }`.
- `POST /api/v1/calls/visitor/{call_id}/accept` (`{"visitor_id": "v_..."}`) → accepts an admin callback and returns `{ "call_id", "room_name", "livekit_url", "token" }`.
- `POST /api/v1/calls/visitor/{call_id}/reject` (`{"visitor_id": "v_..."}`) → declines an admin callback.

---

## Store Admin Endpoints (`Authorization: Bearer sk_...`)

> Always call these from a server-side route on your store backend (such as `/api/admin/haqplus/calls`) after verifying your store's admin session cookie. Never expose `sk_...` to the browser.

- `GET /api/v1/calls/incoming` → marks admin online and returns `{ "livekit_configured", "live_call_enabled", "web_push_enabled", "vapid_public_key", "ringing": [...], "recent": [...] }`.
- `POST /api/v1/calls/{call_id}/accept` (`{"admin_name": "Support"}`) → marks call `active` and returns `{ "livekit_url", "token", ... }`.
- `POST /api/v1/calls/{call_id}/reject` → declines a ringing inbound call.
- `POST /api/v1/calls/{call_id}/end` → ends an active call or cancels an outbound callback.
- `POST /api/v1/calls/callback` (`{"visitor_id": "v_...", "caller_name": "...", "caller_phone": "...", "caller_page_url": "...", "admin_name": "Store Support"}`) → starts a live outbound callback to an online or push-subscribed visitor.

---

## Connecting Audio with `livekit-client`

```ts
import { Room, RoomEvent, Track } from "livekit-client";

const room = new Room({ adaptiveStream: true, dynacast: true });
room.on(RoomEvent.TrackSubscribed, (track) => {
  if (track.kind === Track.Kind.Audio) {
    const el = track.attach();
    el.autoplay = true;
    document.body.appendChild(el);
  }
});

await room.connect(data.livekit_url, data.token);
await room.startAudio().catch(() => {});
await room.localParticipant.setMicrophoneEnabled(true);
```
