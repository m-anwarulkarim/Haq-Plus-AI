import json
import time
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import SessionFactory
from app.integrations import webhook_signing
from app.models import Integration, Order, Product, ProductVariant, SyncRun, Tenant, WebhookEvent
from tests.helpers import bearer, make_tenant
from tests.helpers_catalog import SHIRT_VARIANTS, shop_item
from tests.helpers_orders import (
    connect_store,
    enable_webhook,
    envelope,
    post_event,
    signed_headers,
    store_order,
    store_routes,
)

API = "/api/v1"


async def setup(client: AsyncClient, store: Any, slug: str = "acme", **overrides: Any) -> tuple[Any, str]:
    issued = await make_tenant(slug)
    await connect_store(client, store, issued, **overrides)
    secret = await enable_webhook(client, issued)
    synced = await client.post(f"{API}/integrations/sync", headers=bearer(issued))
    assert synced.status_code == 200, synced.text
    return issued, secret


async def products_by_external(tenant_id: Any) -> dict[str, Product]:
    async with SessionFactory() as session:
        rows = await session.scalars(select(Product).where(Product.tenant_id == tenant_id))
        return {p.external_id: p for p in rows}


async def event_rows() -> list[WebhookEvent]:
    async with SessionFactory() as session:
        return list(await session.scalars(select(WebhookEvent).order_by(WebhookEvent.received_at)))


async def webhook_runs(tenant_id: Any) -> list[SyncRun]:
    async with SessionFactory() as session:
        return list(
            await session.scalars(select(SyncRun).where(SyncRun.tenant_id == tenant_id, SyncRun.trigger == "webhook"))
        )


# --- authentication -------------------------------------------------------------------------


async def test_valid_signature_is_accepted_and_recorded(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    response = await post_event(client, issued.public_key, secret, "catalog.unknown_thing", {})

    assert response.status_code == 200 and response.json() == {"status": "ignored"}
    (row,) = await event_rows()
    assert (row.event_type, row.status) == ("catalog.unknown_thing", "ignored")


@pytest.mark.parametrize(
    "tamper",
    [
        {webhook_signing.SIGNATURE_HEADER: "sha256=" + "0" * 64},
        {webhook_signing.SIGNATURE_HEADER: None},
        {webhook_signing.TIMESTAMP_HEADER: None},
        {webhook_signing.TIMESTAMP_HEADER: "not-a-number"},
        {webhook_signing.TIMESTAMP_HEADER: str(int(time.time()) - 301)},
        {webhook_signing.TIMESTAMP_HEADER: str(int(time.time()) + 301)},
    ],
)
async def test_bad_signature_or_timestamp_is_rejected_uniformly(
    client: AsyncClient, store: Any, tamper: dict[str, Any]
) -> None:
    issued, secret = await setup(client, store)

    response = await post_event(client, issued.public_key, secret, "inventory.updated", {"id": "3", "stock": 1}, **tamper)

    assert response.status_code == 401 and response.json() == {"detail": "Invalid webhook request"}
    assert await event_rows() == []


async def test_signature_covers_the_raw_body_and_timestamp(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    body = envelope("catalog.resync_requested", {})
    headers = signed_headers(secret, body)

    tampered = await client.post(f"{API}/webhooks/store/{issued.public_key}", content=body + b" ", headers=headers)
    other_ts = {**headers, webhook_signing.TIMESTAMP_HEADER: str(int(headers[webhook_signing.TIMESTAMP_HEADER]) + 1)}
    retimed = await client.post(f"{API}/webhooks/store/{issued.public_key}", content=body, headers=other_ts)

    assert tampered.status_code == 401 and retimed.status_code == 401


async def test_signature_from_another_tenants_secret_is_rejected(client: AsyncClient, store: Any) -> None:
    first, _ = await setup(client, store, "acme")
    other, other_secret = await setup(client, store, "globex")

    response = await post_event(client, first.public_key, other_secret, "catalog.unknown", {})

    assert response.status_code == 401


async def test_unknown_key_suspended_tenant_and_disabled_webhook_look_the_same(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    unknown = await post_event(client, "pk_does-not-exist", secret, "x", {})
    await client.post(f"{API}/integrations/webhook/disable", headers=bearer(issued))
    disabled = await post_event(client, issued.public_key, secret, "x", {})
    await client.post(f"{API}/integrations/webhook/enable", headers=bearer(issued))
    async with SessionFactory() as session:
        (await session.get(Tenant, issued.tenant.id)).is_active = False  # type: ignore[union-attr]
        await session.commit()
    suspended = await post_event(client, issued.public_key, secret, "x", {})

    responses = [unknown, disabled, suspended]
    assert {r.status_code for r in responses} == {401}
    assert len({r.text for r in responses}) == 1


async def test_oversized_body_is_refused_before_processing(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    body = json.dumps({"event": "x", "data": "a" * 1_100_000}).encode()

    response = await client.post(
        f"{API}/webhooks/store/{issued.public_key}", content=body, headers=signed_headers(secret, body)
    )

    assert response.status_code == 413 and await event_rows() == []


async def test_rate_limit_applies_per_tenant(client: AsyncClient, store: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    issued, secret = await setup(client, store)
    limiter = SlidingWindowLimiter(2)
    monkeypatch.setattr("app.services.webhook_service.get_webhook_limiter", lambda: limiter)

    codes = [(await post_event(client, issued.public_key, secret, "x", {})).status_code for _ in range(3)]

    assert codes == [200, 200, 429]


# --- envelope, idempotency ------------------------------------------------------------------


async def test_replayed_event_id_is_a_duplicate_and_does_nothing(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    data = shop_item(3, "Red T-Shirt v2", 50000)

    first = await post_event(client, issued.public_key, secret, "product.upserted", data, event_id="evt-1")
    changed = shop_item(3, "Should Not Apply", 1000)
    second = await post_event(client, issued.public_key, secret, "product.upserted", changed, event_id="evt-1")

    assert first.json() == {"status": "processed"} and second.json() == {"status": "duplicate"}
    assert (await products_by_external(issued.tenant.id))["3"].name == "Red T-Shirt v2"
    assert len(await event_rows()) == 1 and len(await webhook_runs(issued.tenant.id)) == 1


async def test_same_event_id_for_different_tenants_is_independent(client: AsyncClient, store: Any) -> None:
    first, first_secret = await setup(client, store, "acme")
    second, second_secret = await setup(client, store, "globex")

    a = await post_event(client, first.public_key, first_secret, "x", {}, event_id="shared")
    b = await post_event(client, second.public_key, second_secret, "x", {}, event_id="shared")

    assert a.json() == b.json() == {"status": "ignored"}


@pytest.mark.parametrize(
    ("content", "event_id"),
    [(b"not json", "evt-bad"), (b'["a"]', "evt-bad"), (b'{"data": 1}', "evt-bad"), (b'{"event": 5}', "evt-bad")],
)
async def test_malformed_body_is_422_and_leaves_a_failed_row(
    client: AsyncClient, store: Any, content: bytes, event_id: str
) -> None:
    issued, secret = await setup(client, store)

    response = await client.post(
        f"{API}/webhooks/store/{issued.public_key}", content=content, headers=signed_headers(secret, content, event_id)
    )

    assert response.status_code == 422
    (row,) = await event_rows()
    assert (row.status, row.event_id) == ("failed", event_id) and row.error


async def test_missing_event_id_header_is_422(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    response = await post_event(client, issued.public_key, secret, "x", {}, **{webhook_signing.EVENT_ID_HEADER: ""})

    assert response.status_code == 422


async def test_a_failed_event_can_be_redelivered_with_the_same_id(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    bad = await post_event(client, issued.public_key, secret, "product.upserted", {"nothing": True}, event_id="evt-r")
    good = await post_event(client, issued.public_key, secret, "product.upserted", shop_item(9, "Mug", 12000), event_id="evt-r")

    assert bad.status_code == 422 and good.status_code == 200
    (row,) = await event_rows()
    assert row.status == "processed" and row.error is None
    assert "9" in await products_by_external(issued.tenant.id)


async def test_event_id_in_body_must_match_the_header(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    body = envelope("x", {}, event_id="body-id")

    response = await client.post(
        f"{API}/webhooks/store/{issued.public_key}", content=body, headers=signed_headers(secret, body, "header-id")
    )

    assert response.status_code == 422


# --- catalog events -------------------------------------------------------------------------


async def test_product_upserted_uses_the_saved_mapping_and_never_deactivates_others(
    client: AsyncClient, store: Any
) -> None:
    issued, secret = await setup(client, store)
    before = await products_by_external(issued.tenant.id)
    item = shop_item(3, "Red T-Shirt Deluxe", 55000, stock=7)

    response = await post_event(client, issued.public_key, secret, "product.upserted", item)

    assert response.json() == {"status": "processed"}
    after = await products_by_external(issued.tenant.id)
    assert after["3"].name == "Red T-Shirt Deluxe" and str(after["3"].price) == "550.00"
    assert after["3"].stock_quantity == 7 and after["3"].id == before["3"].id
    assert after["4"].is_active and after["4"].name == "Blue Cap"  # untouched
    (run,) = await webhook_runs(issued.tenant.id)
    assert (run.kind, run.status) == ("products", "success") and run.counts["updated"] == 1


async def test_product_upserted_creates_new_products_and_variants_from_a_list(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    shirt = shop_item(7, "Linen Shirt", 250000, variants=SHIRT_VARIANTS, stock=None)

    response = await post_event(client, issued.public_key, secret, "product.upserted", [shirt, shop_item(8, "Scarf", 9000)])

    assert response.status_code == 200
    products = await products_by_external(issued.tenant.id)
    assert {"7", "8", "3", "4"} <= set(products)
    async with SessionFactory() as session:
        variants = list(await session.scalars(select(ProductVariant).where(ProductVariant.product_id == products["7"].id)))
    assert sorted(v.external_id for v in variants) == ["v-l", "v-m"]
    assert (await webhook_runs(issued.tenant.id))[0].counts["created"] == 2


async def test_product_upserted_with_nothing_valid_fails_without_writing(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    response = await post_event(client, issued.public_key, secret, "product.upserted", {"id": 5})

    assert response.status_code == 422 and "valid product" in response.json()["detail"]
    assert (await event_rows())[0].status == "failed" and await webhook_runs(issued.tenant.id) == []


async def test_product_deleted_deactivates_by_id_or_object_only(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    scalar_form = await post_event(client, issued.public_key, secret, "product.deleted", ["3"])
    object_form = await post_event(client, issued.public_key, secret, "product.deleted", {"id": "4"})
    nothing = await post_event(client, issued.public_key, secret, "product.deleted", ["nope"])

    assert scalar_form.json() == object_form.json() == {"status": "processed"}
    assert nothing.json() == {"status": "ignored"}
    products = await products_by_external(issued.tenant.id)
    assert not products["3"].is_active and not products["4"].is_active


async def test_product_deleted_can_target_one_variant(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    shirt = shop_item(7, "Linen Shirt", 250000, variants=SHIRT_VARIANTS, stock=None)
    await post_event(client, issued.public_key, secret, "product.upserted", shirt)

    await post_event(client, issued.public_key, secret, "product.deleted", {"id": "7", "variant_id": "v-l"})

    products = await products_by_external(issued.tenant.id)
    assert products["7"].is_active
    async with SessionFactory() as session:
        variants = {v.external_id: v.is_active for v in await session.scalars(select(ProductVariant))}
    assert variants == {"v-m": True, "v-l": False}


async def test_inventory_updated_changes_only_the_provided_fields(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    before = (await products_by_external(issued.tenant.id))["3"]

    response = await post_event(client, issued.public_key, secret, "inventory.updated", {"id": "3", "stock": 0})

    assert response.json() == {"status": "processed"}
    after = (await products_by_external(issued.tenant.id))["3"]
    assert after.stock_quantity == 0 and after.in_stock is False
    assert (after.price, after.name, after.description) == (before.price, before.name, before.description)

    price_only = await post_event(client, issued.public_key, secret, "inventory.updated", {"id": "3", "price_cents": 51234})
    after = (await products_by_external(issued.tenant.id))["3"]
    assert price_only.status_code == 200 and str(after.price) == "512.34" and after.stock_quantity == 0


async def test_inventory_updated_for_a_variant_and_unknown_products(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    shirt = shop_item(7, "Linen Shirt", 250000, variants=SHIRT_VARIANTS, stock=None)
    await post_event(client, issued.public_key, secret, "product.upserted", shirt)

    variant = await post_event(
        client, issued.public_key, secret, "inventory.updated", [{"id": "7", "variant_id": "v-l", "qty": 5, "price_cents": 270000}]
    )
    unknown = await post_event(client, issued.public_key, secret, "inventory.updated", {"id": "ghost", "stock": 3})

    assert variant.json() == {"status": "processed"} and unknown.json() == {"status": "ignored"}
    async with SessionFactory() as session:
        v = {x.external_id: x for x in await session.scalars(select(ProductVariant))}
    assert v["v-l"].stock_quantity == 5 and v["v-l"].in_stock is True and str(v["v-l"].price) == "2700.00"
    assert v["v-m"].stock_quantity == 3  # the other variant is untouched


async def test_resync_requested_schedules_an_immediate_sync(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store, sync_interval_minutes=60)
    async with SessionFactory() as session:
        integration = await session.scalar(select(Integration).where(Integration.tenant_id == issued.tenant.id))
        integration.next_sync_at = None if integration is None else integration.next_sync_at.replace(year=2099)  # type: ignore[union-attr]
        await session.commit()

    response = await post_event(client, issued.public_key, secret, "catalog.resync_requested", {})

    assert response.json() == {"status": "processed"}
    async with SessionFactory() as session:
        due = await session.scalar(select(func.now() >= Integration.next_sync_at).where(Integration.tenant_id == issued.tenant.id))
    assert due is True


async def test_resync_is_ignored_when_automatic_sync_is_off(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    response = await post_event(client, issued.public_key, secret, "catalog.resync_requested", {})

    assert response.json() == {"status": "ignored"}


# --- order events ---------------------------------------------------------------------------


async def test_order_events_go_through_the_orders_mapping(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    created = await post_event(client, issued.public_key, secret, "order.created", store_order("A-100"))
    updated = await post_event(
        client, issued.public_key, secret, "order.updated",
        store_order("A-100", "Dispatched", payment="PAID", tracking={"number": "TRK1", "url": "https://track.test/TRK1"}),
    )

    assert created.status_code == updated.status_code == 200
    async with SessionFactory() as session:
        (order,) = list(await session.scalars(select(Order).where(Order.tenant_id == issued.tenant.id)))
    assert (order.fulfillment_status, order.payment_status, order.source) == ("shipped", "paid", "store")
    assert order.tracking_number == "TRK1" and order.external_status_text == "Dispatched"
    assert await webhook_runs(issued.tenant.id) == []  # order events do not write sync runs


async def test_order_event_without_a_configured_orders_mapping_fails(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(store_routes())
    from tests.helpers import integration_body

    await client.put(f"{API}/integrations", json=integration_body(), headers=bearer(issued))
    secret = await enable_webhook(client, issued)

    response = await post_event(client, issued.public_key, secret, "order.updated", store_order("A-1"))

    assert response.status_code == 422 and "orders mapping" in response.json()["detail"]


async def test_sample_catalog_is_unchanged_by_failed_events(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    await post_event(client, issued.public_key, secret, "inventory.updated", "garbage")

    products = await products_by_external(issued.tenant.id)
    assert set(products) == {"3", "4"} and all(p.is_active for p in products.values())


async def test_concurrent_deliveries_of_one_event_are_processed_once(client: AsyncClient, store: Any) -> None:
    import asyncio

    issued, secret = await setup(client, store)
    item = shop_item(9, "Mug", 12000)

    responses = await asyncio.gather(
        *(post_event(client, issued.public_key, secret, "product.upserted", item, event_id="evt-same") for _ in range(4))
    )

    assert sorted(r.json()["status"] for r in responses) == ["duplicate", "duplicate", "duplicate", "processed"]
    assert len(await event_rows()) == 1 and len(await webhook_runs(issued.tenant.id)) == 1


async def test_the_event_row_keeps_a_hash_of_the_body_and_no_payload(client: AsyncClient, store: Any) -> None:
    import hashlib

    issued, secret = await setup(client, store)
    body = envelope("ping", {"secret_data": "hello"})
    headers = signed_headers(secret, body, "evt-h")

    await client.post(f"{API}/webhooks/store/{issued.public_key}", content=body, headers=headers)

    (row,) = await event_rows()
    assert row.payload_hash == hashlib.sha256(body).hexdigest() and "hello" not in str(row.__dict__)


async def test_variant_stock_changes_move_the_product_availability(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)
    shirt = shop_item(7, "Linen Shirt", 250000, variants=SHIRT_VARIANTS, stock=None)
    await post_event(client, issued.public_key, secret, "product.upserted", shirt)
    assert (await products_by_external(issued.tenant.id))["7"].in_stock is True

    await post_event(client, issued.public_key, secret, "inventory.updated", {"id": "7", "variant_id": "v-m", "qty": 0})
    sold_out = (await products_by_external(issued.tenant.id))["7"]
    await post_event(client, issued.public_key, secret, "inventory.updated", {"id": "7", "variant_id": "v-l", "qty": 4})
    restocked = (await products_by_external(issued.tenant.id))["7"]

    assert sold_out.in_stock is False and restocked.in_stock is True


async def test_an_event_for_a_manual_product_id_space_cannot_touch_it(client: AsyncClient, store: Any) -> None:
    issued, secret = await setup(client, store)

    response = await post_event(client, issued.public_key, secret, "product.deleted", ["manual-abc"])

    assert response.json() == {"status": "ignored"}
