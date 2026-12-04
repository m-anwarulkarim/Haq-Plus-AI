import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from app.core.crypto import decrypt
from app.db.session import SessionFactory
from app.models import AuditLog, Integration
from tests.helpers import admin, bearer, integration_body, make_tenant
from tests.helpers_orders import connect_store, enable_webhook, post_event

API = "/api/v1/integrations/webhook"


async def stored_secret(tenant_id: Any) -> str | None:
    async with SessionFactory() as session:
        return await session.scalar(
            select(Integration.webhook_secret_encrypted).where(Integration.tenant_id == tenant_id)
        )


async def test_status_before_any_secret(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)

    body = (await client.get(API, headers=bearer(issued))).json()

    assert body == {
        "enabled": False,
        "url": f"/api/v1/webhooks/store/{issued.public_key}",
        "has_secret": False,
        "events_last_24h": 0,
        "last_event_at": None,
    }


async def test_rotate_returns_the_secret_once_stores_it_encrypted_and_enables(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)

    rotated = await client.post(f"{API}/rotate", headers=bearer(issued))
    secret = rotated.json()["secret"]
    status = (await client.get(API, headers=bearer(issued))).json()

    assert secret.startswith("whsec_") and "secret" not in status
    assert status["enabled"] is True and status["has_secret"] is True
    ciphertext = await stored_secret(issued.tenant.id)
    assert ciphertext != secret and decrypt(ciphertext or "") == secret
    integration = (await client.get("/api/v1/integrations", headers=bearer(issued))).json()
    assert integration["webhook_enabled"] is True and integration["has_webhook_secret"] is True
    assert secret not in str(integration)


async def test_rotating_invalidates_the_old_secret(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)
    old = await enable_webhook(client, issued)
    new = await enable_webhook(client, issued)

    stale = await post_event(client, issued.public_key, old, "x", {})
    fresh = await post_event(client, issued.public_key, new, "x", {})

    assert old != new and stale.status_code == 401 and fresh.status_code == 200


async def test_disable_enable_and_delete(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)
    no_secret = await client.post(f"{API}/enable", headers=bearer(issued))
    secret = await enable_webhook(client, issued)

    disabled = await client.post(f"{API}/disable", headers=bearer(issued))
    blocked = await post_event(client, issued.public_key, secret, "x", {})
    enabled = await client.post(f"{API}/enable", headers=bearer(issued))
    allowed = await post_event(client, issued.public_key, secret, "x", {})
    deleted = await client.delete(API, headers=bearer(issued))
    status = (await client.get(API, headers=bearer(issued))).json()

    assert no_secret.status_code == 409
    assert disabled.json()["enabled"] is False and blocked.status_code == 401
    assert enabled.json()["enabled"] is True and allowed.status_code == 200
    assert deleted.status_code == 204 and status["has_secret"] is False and status["enabled"] is False
    assert await stored_secret(issued.tenant.id) is None


async def test_management_needs_a_saved_connection(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    rotate = await client.post(f"{API}/rotate", headers=bearer(issued))
    status = await client.get(API, headers=bearer(issued))

    assert rotate.status_code == 409
    assert status.status_code == 200 and status.json()["has_secret"] is False


async def test_events_list_shows_status_type_error_and_only_own_events(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    other = await make_tenant("globex")
    await connect_store(client, store, issued)
    await connect_store(client, store, other)
    secret = await enable_webhook(client, issued)
    other_secret = await enable_webhook(client, other)
    await post_event(client, issued.public_key, secret, "ping", {}, event_id="e1")
    await post_event(client, issued.public_key, secret, "product.upserted", {"id": 1}, event_id="e2")
    await post_event(client, other.public_key, other_secret, "ping", {}, event_id="e3")

    events = (await client.get(f"{API}/events?limit=10", headers=bearer(issued))).json()
    status = (await client.get(API, headers=bearer(issued))).json()

    assert [(e["event_id"], e["status"]) for e in events] == [("e2", "failed"), ("e1", "ignored")]
    assert events[0]["error"] and events[1]["event_type"] == "ping"
    assert status["events_last_24h"] == 2 and status["last_event_at"] is not None
    assert (await client.get(f"{API}/events?limit=0", headers=bearer(issued))).status_code == 422


async def test_url_uses_the_oldest_active_public_key(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)
    second = await client.post(f"/api/v1/admin/tenants/{issued.tenant.id}/keys", json={"label": "extra"}, headers=admin())

    url = (await client.get(API, headers=bearer(issued))).json()["url"]

    assert url == f"/api/v1/webhooks/store/{issued.public_key}" and second.status_code in (200, 201)


async def test_admin_webhook_management_is_audited_without_secrets(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)
    base = f"/api/v1/admin/tenants/{issued.tenant.id}/integration/webhook"

    rotated = await client.post(f"{base}/rotate", headers=admin())
    disabled = await client.post(f"{base}/disable", headers=admin())
    enabled = await client.post(f"{base}/enable", headers=admin())
    status = await client.get(base, headers=admin())
    events = await client.get(f"{base}/events", headers=admin())
    unknown = await client.post(f"/api/v1/admin/tenants/{uuid.UUID(int=1)}/integration/webhook/rotate", headers=admin())

    assert rotated.status_code == 200 and disabled.json()["enabled"] is False and enabled.json()["enabled"] is True
    assert status.json()["has_secret"] is True and events.json() == [] and unknown.status_code == 404
    async with SessionFactory() as session:
        logs = list(await session.scalars(select(AuditLog).where(AuditLog.action.like("webhook.%")).order_by(AuditLog.created_at)))
    assert [log.action for log in logs] == ["webhook.rotate", "webhook.disable", "webhook.enable"]
    assert rotated.json()["secret"] not in str([(log.summary, log.details) for log in logs])


async def test_admin_cannot_manage_a_tenant_without_connection(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.post(f"/api/v1/admin/tenants/{issued.tenant.id}/integration/webhook/rotate", headers=admin())

    assert response.status_code == 409


async def test_put_integration_does_not_clear_webhook_state(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued)
    await enable_webhook(client, issued)

    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(issued))

    status = (await client.get(API, headers=bearer(issued))).json()
    assert status["enabled"] is True and status["has_secret"] is True
