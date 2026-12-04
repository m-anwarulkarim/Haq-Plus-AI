import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text

from app.core.crypto import decrypt, hashes_match, keyed_hash
from app.db.session import SessionFactory
from app.models import AuditLog, Order, WebhookEvent
from app.services import pii, pii_retention
from tests.helpers import admin, bearer, make_order, make_tenant
from tests.helpers_orders import build_world, chat_order, store_order

API = "/api/v1"
PHONE = "01712345678"


def test_phone_normalisation_makes_bangladesh_formats_equal() -> None:
    forms = ["01712345678", "+8801712345678", "8801712345678", "+880 1712-345678", "00880 1712 345678", "1712345678"]

    assert {pii.normalize_phone(f) for f in forms} == {"01712345678"}
    assert pii.normalize_phone("+1 (415) 555-0100") == "14155550100"
    assert pii.normalize_phone("12345") is None and pii.normalize_phone(None) is None and pii.normalize_phone("abc") is None


def test_email_normalisation() -> None:
    assert pii.normalize_email("  Rahim@Example.COM ") == "rahim@example.com"
    assert pii.normalize_email("nope") is None and pii.normalize_email("") is None


def test_hashes_are_keyed_distinct_by_kind_and_stable() -> None:
    digest = pii.phone_hash("+8801712345678")

    assert digest == pii.phone_hash("01712345678") and len(digest or "") == 64
    assert digest not in {hashlib.sha256(b"01712345678").hexdigest(), hashlib.md5(b"01712345678").hexdigest()}  # noqa: S324
    assert digest != keyed_hash("phone:01712345678", b"another-purpose")
    assert pii.email_hash("a@b.co") != pii.phone_hash("a@b.co") and pii.phone_hash("abc") is None
    assert hashes_match(digest, pii.phone_hash(PHONE)) and not hashes_match(digest, None) and not hashes_match(None, None)


def test_masks_hide_most_of_each_value() -> None:
    assert pii.mask_phone("01712345678") == "01*******78" and pii.mask_phone("123") == "***" and pii.mask_phone(None) is None
    assert pii.mask_email("alice@example.com") == "a***@example.com" and pii.mask_email(None) is None
    assert pii.mask_name("Rahim Uddin") == "R*** U***"
    assert pii.mask_address("House 1, Road 2, Dhaka") == "House 1, Roa…" and pii.mask_address("Short") == "Short"
    assert pii.last_part_of_address("House 1, Road 2, Dhaka") == "…, Dhaka"
    assert pii.last_part_of_address("Somewhere") == "***omewhere" and pii.last_part_of_address("") is None


async def raw(order_id: Any) -> dict[str, Any]:
    async with SessionFactory() as session:
        return dict((await session.execute(text("SELECT * FROM orders WHERE id = :i"), {"i": order_id})).mappings().one())


async def test_chat_orders_store_contact_details_encrypted_with_lookup_hashes(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)

    placed, proposal, _ = await chat_order(world.tenant_id, world.product_id(), name="Rahim", address="House 1, Road 2, Dhaka")

    row = await raw(placed.order_id)
    assert "Rahim" not in json.dumps(row, default=str) and PHONE not in json.dumps(row, default=str)
    assert "House 1" not in json.dumps(row, default=str)
    assert decrypt(row["customer_name_encrypted"]) == "Rahim" and decrypt(row["customer_phone_encrypted"]) == PHONE
    assert json.loads(decrypt(row["shipping_address_encrypted"]))["line"] == "House 1, Road 2, Dhaka"
    assert row["customer_phone_hash"] == pii.phone_hash(PHONE) and row["customer_email_hash"] is None
    assert (row["source"], row["fulfillment_status"], row["payment_status"]) == ("chat", "unfulfilled", "unpaid")
    assert proposal["customer"]["phone"] == PHONE  # the pushed payload is unchanged
    assert json.loads(world.state.pushes[0].content)["customer"] == {"name": "Rahim", "phone": PHONE, "address": "House 1, Road 2, Dhaka"}


async def test_imported_orders_are_encrypted_too_and_keep_the_structured_address(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("WEB-1")]
    await client.post(f"{API}/integrations/orders/sync", headers=bearer(world.issued))

    async with SessionFactory() as session:
        order = await session.scalar(select(Order).where(Order.external_order_id == "WEB-1"))
    row = await raw(order.id)  # type: ignore[union-attr]

    dumped = json.dumps(row, default=str)
    for private in ("Rahim", "8801712345678", "example.com", "Dhaka", "1207"):
        assert private not in dumped
    contact = pii.read_contact(order)  # type: ignore[arg-type]
    assert (contact.name, contact.phone, contact.email) == ("Rahim Uddin", "+8801712345678", "rahim@example.com")
    assert contact.address == "House 1, Road 2, Dhaka, 1207" and contact.address_parts["city"] == "Dhaka"  # type: ignore[index]
    assert row["customer_phone_hash"] == pii.phone_hash(PHONE) and row["customer_email_hash"] == pii.email_hash("rahim@example.com")


async def test_the_owner_sees_full_details_and_the_new_fields(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    await chat_order(world.tenant_id, world.product_id())
    world.state.feed = [store_order("WEB-1", "Dispatched", payment="PAID", tracking={"number": "T1", "url": "https://t.test/1"})]
    await client.post(f"{API}/integrations/orders/sync", headers=bearer(world.issued))

    orders = (await client.get(f"{API}/orders", headers=bearer(world.issued))).json()

    by_source = {o["source"]: o for o in orders}
    chat, imported = by_source["chat"], by_source["store"]
    assert (chat["customer_name"], chat["customer_phone"], chat["customer_email"]) == ("Rahim", PHONE, None)
    assert chat["shipping_address"] == "House 1, Road 2, Dhaka"
    assert (chat["push_attempts"], chat["failure_kind"], chat["next_push_at"]) == (1, None, None)
    assert imported["customer_phone"] == "+8801712345678" and imported["customer_email"] == "rahim@example.com"
    assert (imported["fulfillment_status"], imported["payment_status"], imported["tracking_number"]) == ("shipped", "paid", "T1")
    assert imported["external_status_text"] == "Dispatched" and imported["store_created_at"].startswith("2026-03-01T10:00")
    assert imported["store_updated_at"] and imported["pii_erased_at"] is None and imported["items"][0]["product_name"] == "Red T-Shirt"


async def test_tenant_order_filters(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    await chat_order(world.tenant_id, world.product_id())
    world.state.feed = [store_order("W-1", "Dispatched", payment="PAID"), store_order("W-2")]
    await client.post(f"{API}/integrations/orders/sync", headers=bearer(world.issued))

    async def numbers(query: str) -> list[str | None]:
        response = await client.get(f"{API}/orders?{query}", headers=bearer(world.issued))
        assert response.status_code == 200, response.text
        return sorted(str(o["external_order_id"]) for o in response.json())

    assert await numbers("fulfillment_status=shipped") == ["W-1"]
    assert await numbers("payment_status=paid") == ["W-1"]
    assert await numbers("source=store") == ["W-1", "W-2"] and await numbers("source=chat") == ["S-1"]
    assert await numbers("status=confirmed&source=store&fulfillment_status=processing") == ["W-2"]
    assert (await client.get(f"{API}/orders?source=web", headers=bearer(world.issued))).status_code == 422


async def test_other_tenants_never_see_these_orders(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    rival = await make_tenant("rival")
    await chat_order(world.tenant_id, world.product_id())

    assert (await client.get(f"{API}/orders", headers=bearer(rival))).json() == []


# --- admin: masking and the audited PII view --------------------------------------------------


async def test_admin_list_and_detail_are_masked_by_default(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id(), address="House 1, Road 2, Dhaka")

    listing = (await client.get(f"{API}/admin/orders", headers=admin())).json()["items"][0]
    detail = (await client.get(f"{API}/admin/orders/{placed.order_id}", headers=admin())).json()

    for view in (listing, detail):
        assert (view["customer_name"], view["customer_phone"], view["customer_email"]) == ("R***", "01*******78", None)
        assert view["shipping_address"] == "House 1, Roa…" and view["contact_masked"] is True
        assert "Rahim" not in json.dumps(view) and PHONE not in json.dumps(view)
    assert detail["fulfillment_status"] == "unfulfilled" and detail["source"] == "chat" and detail["push_attempts"] == 1
    assert detail["items"][0]["line_total"] == "900.00"


async def test_viewing_pii_returns_the_details_and_audits_without_them(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())

    response = await client.get(f"{API}/admin/orders/{placed.order_id}/pii", headers=admin())

    assert response.json() == {
        "customer_name": "Rahim", "customer_phone": PHONE, "customer_email": None,
        "shipping_address": "House 1, Road 2, Dhaka", "shipping_address_parts": None, "pii_erased_at": None,
    }  # fmt: skip
    async with SessionFactory() as session:
        (log,) = list(await session.scalars(select(AuditLog).where(AuditLog.action == "order.pii_view")))
    assert log.tenant_id == world.tenant_id and log.entity_id == str(placed.order_id)
    blob = json.dumps([log.summary, log.details, log.entity_id])
    for private in ("Rahim", PHONE, "House 1", "Road 2"):
        assert private not in blob


async def test_pii_view_needs_admin_and_a_real_order(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())

    tenant_key = await client.get(f"{API}/admin/orders/{placed.order_id}/pii", headers=bearer(world.issued))
    anonymous = await client.get(f"{API}/admin/orders/{placed.order_id}/pii")
    missing = await client.get(f"{API}/admin/orders/{'0' * 8}-0000-0000-0000-{'0' * 12}/pii", headers=admin())

    assert (tenant_key.status_code, anonymous.status_code, missing.status_code) == (401, 401, 404)


async def test_viewing_pii_of_an_erased_order_is_empty(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())
    async with SessionFactory() as session:
        await pii_retention.purge_expired(session, datetime.now(UTC))
        await session.execute(text("UPDATE orders SET customer_phone_encrypted = NULL, customer_name_encrypted = NULL, shipping_address_encrypted = NULL, pii_erased_at = now()"))
        await session.commit()

    body = (await client.get(f"{API}/admin/orders/{placed.order_id}/pii", headers=admin())).json()

    assert body["customer_phone"] is None and body["pii_erased_at"] is not None


async def test_admin_filters_and_search_by_phone(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    await chat_order(world.tenant_id, world.product_id())
    world.state.feed = [store_order("W-1", "Delivered", payment="PAID", customer={"name": "K", "phone": "01555000111", "email": "k@x.co"})]
    await client.post(f"{API}/integrations/orders/sync", headers=bearer(world.issued))

    async def count(query: str) -> int:
        return (await client.get(f"{API}/admin/orders?{query}", headers=admin())).json()["total"]

    assert await count("fulfillment_status=delivered") == 1 and await count("payment_status=paid") == 1
    assert await count("source=chat") == 1 and await count("source=store") == 1
    assert await count("search=%2B8801712345678") == 1  # found through the keyed hash
    assert await count("search=k@x.co") == 1 and await count("search=W-1") == 1 and await count("search=01999999999") == 0


async def test_admin_can_edit_fulfilment_payment_and_tracking_with_an_audit_trail(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())

    response = await client.patch(
        f"{API}/admin/orders/{placed.order_id}",
        json={"fulfillment_status": "shipped", "payment_status": "paid", "tracking_number": "TRK5", "tracking_url": "https://t.test/5"},
        headers=admin(),
    )
    invalid = await client.patch(f"{API}/admin/orders/{placed.order_id}", json={"fulfillment_status": "lost"}, headers=admin())
    null_state = await client.patch(f"{API}/admin/orders/{placed.order_id}", json={"payment_status": None}, headers=admin())
    bad_url = await client.patch(f"{API}/admin/orders/{placed.order_id}", json={"tracking_url": "javascript:alert(1)"}, headers=admin())

    body = response.json()
    assert response.status_code == 200 and (body["fulfillment_status"], body["payment_status"], body["tracking_number"]) == ("shipped", "paid", "TRK5")
    assert (invalid.status_code, null_state.status_code, bad_url.status_code) == (422, 422, 422)
    async with SessionFactory() as session:
        (log,) = list(await session.scalars(select(AuditLog).where(AuditLog.action == "order.update")))
    assert set(log.details) == {"fulfillment_status", "payment_status", "tracking_number", "tracking_url"}
    assert PHONE not in json.dumps(log.details) and "Rahim" not in json.dumps(log.details)


async def test_confirming_a_failed_order_by_hand_clears_its_retry_state(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    import httpx

    world.state.push = lambda request: httpx.Response(503)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())

    response = await client.patch(f"{API}/admin/orders/{placed.order_id}", json={"status": "confirmed"}, headers=admin())

    body = response.json()
    assert (body["status"], body["failure_reason"], body["failure_kind"], body["next_push_at"]) == ("confirmed", None, None, None)


# --- retention --------------------------------------------------------------------------------


async def old_and_new_orders(world: Any) -> tuple[Any, Any]:
    old, _, _ = await chat_order(world.tenant_id, world.product_id())
    new, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref="cust-newer-00000000001")
    async with SessionFactory() as session:
        await session.execute(
            text("UPDATE orders SET created_at = :old WHERE id = :id"), {"old": datetime.now(UTC) - timedelta(days=100), "id": old.order_id}
        )
        await session.commit()
    return old, new


async def test_retention_erases_only_expired_orders_of_tenants_that_set_it(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    keeper = await build_world(client, store, "keeper")
    old, new = await old_and_new_orders(world)
    keeper_old, _, _ = await chat_order(keeper.tenant_id, keeper.product_id())
    async with SessionFactory() as session:
        await session.execute(text("UPDATE orders SET created_at = now() - interval '400 days' WHERE id = :i"), {"i": keeper_old.order_id})
        await session.execute(text("UPDATE tenants SET pii_retention_days = 90 WHERE id = :i"), {"i": world.tenant_id})
        await session.commit()

    async with SessionFactory() as session:
        erased = await pii_retention.purge_expired(session)
    async with SessionFactory() as session:
        again = await pii_retention.purge_expired(session)

    assert (erased, again) == (1, 0)
    old_row, new_row, keeper_row = await raw(old.order_id), await raw(new.order_id), await raw(keeper_old.order_id)
    for column in ("customer_name_encrypted", "customer_phone_encrypted", "shipping_address_encrypted", "customer_phone_hash"):
        assert old_row[column] is None and new_row[column] is not None and keeper_row[column] is not None
    assert old_row["pii_erased_at"] is not None and new_row["pii_erased_at"] is None and keeper_row["pii_erased_at"] is None
    assert old_row["total"] == new_row["total"]  # the sale itself stays


async def test_the_maintenance_job_purges_pii_and_old_webhook_events(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    old, _ = await old_and_new_orders(world)
    async with SessionFactory() as session:
        await session.execute(text("UPDATE tenants SET pii_retention_days = 30"))
        session.add_all(
            [
                WebhookEvent(tenant_id=world.tenant_id, event_id="old", event_type="x", status="processed", payload_hash="h",
                             received_at=datetime.now(UTC) - timedelta(days=40)),
                WebhookEvent(tenant_id=world.tenant_id, event_id="fresh", event_type="x", status="processed", payload_hash="h"),
            ]
        )  # fmt: skip
        await session.commit()

    purged, events = await pii_retention.run_maintenance()

    assert (purged, events) == (1, 1)
    async with SessionFactory() as session:
        left = list(await session.scalars(select(WebhookEvent.event_id)))
    assert left == ["fresh"]


async def test_admin_sets_retention_with_validation_and_an_audit_row(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    url = f"{API}/admin/tenants/{issued.tenant.id}"

    ok = await client.patch(url, json={"pii_retention_days": 90}, headers=admin())
    too_low = await client.patch(url, json={"pii_retention_days": 29}, headers=admin())
    too_high = await client.patch(url, json={"pii_retention_days": 3651}, headers=admin())
    detail = (await client.get(url, headers=admin())).json()
    cleared = await client.patch(url, json={"pii_retention_days": None}, headers=admin())

    assert ok.json()["pii_retention_days"] == 90 and detail["pii_retention_days"] == 90
    assert (too_low.status_code, too_high.status_code) == (422, 422) and cleared.json()["pii_retention_days"] is None
    async with SessionFactory() as session:
        logs = list(await session.scalars(select(AuditLog).where(AuditLog.action == "tenant.update").order_by(AuditLog.created_at)))
    assert logs[0].details == {"pii_retention_days": {"old": None, "new": 90}}


async def test_analytics_counts_fulfilment_and_stuck_orders(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await make_order(issued.tenant.id)
    old = await make_order(issued.tenant.id, created_at=datetime.now(UTC) - timedelta(hours=60))
    delivered = await make_order(issued.tenant.id, created_at=datetime.now(UTC) - timedelta(hours=60))
    async with SessionFactory() as session:
        await session.execute(text("UPDATE orders SET fulfillment_status = 'delivered' WHERE id = :i"), {"i": delivered.id})
        await session.commit()

    summary = (await client.get(f"{API}/analytics/summary", headers=bearer(issued))).json()

    assert summary["orders_by_fulfillment"] == {
        "unfulfilled": 2, "processing": 0, "shipped": 0, "delivered": 1, "cancelled": 0, "returned": 0,
    }  # fmt: skip
    assert summary["unfulfilled_over_48h"] == 1 and old.id is not None


@pytest.mark.parametrize("column", ["customer_phone_hash", "customer_email_hash"])
def test_hash_columns_are_indexed_per_tenant(column: str) -> None:
    from app.models import Order as OrderModel

    indexed = {tuple(c.name for c in index.columns) for index in OrderModel.__table__.indexes}
    assert ("tenant_id", column) in indexed
