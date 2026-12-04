import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionFactory
from app.models import Integration, Order, SyncRun
from app.services import order_import, sync_scheduler
from tests.helpers import admin, bearer, integration_body, make_tenant
from tests.helpers_orders import (
    FEED_PATH,
    ORDERS_MAPPING,
    World,
    build_world,
    chat_order,
    feed,
    store_order,
)

API = "/api/v1/integrations"


async def sync_orders(client: AsyncClient, world: World) -> httpx.Response:
    return await client.post(f"{API}/orders/sync", headers=bearer(world.issued))


async def all_orders() -> list[Order]:
    async with SessionFactory() as session:
        return list(await session.scalars(select(Order).order_by(Order.external_order_id)))


async def raw_row(order_id: Any) -> dict[str, Any]:
    async with SessionFactory() as session:
        row = (await session.execute(text("SELECT * FROM orders WHERE id = :id"), {"id": order_id})).mappings().one()
    return dict(row)


async def items_of(order_id: Any) -> list[tuple[str, int, str]]:
    async with SessionFactory() as session:
        rows = await session.execute(
            text("SELECT product_name, quantity, unit_price::text FROM order_items WHERE order_id = :id ORDER BY product_name"),
            {"id": order_id},
        )
        return [tuple(r) for r in rows]  # type: ignore[misc]


async def test_sync_imports_orders_with_status_payment_tracking_and_items(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [
        store_order("A-1", "Dispatched", payment="PAID", tracking={"number": "TRK1", "url": "https://t.test/1"}),
        store_order("A-2", "Cancelled"),
        store_order("A-3", "Mystery"),
    ]

    response = await sync_orders(client, world)

    assert response.json() == {"created": 3, "updated": 0, "skipped": 0, "pages": 1, "complete": True}
    first, second, third = await all_orders()
    assert (first.source, first.status, first.fulfillment_status, first.payment_status) == ("store", "confirmed", "shipped", "paid")
    assert (first.tracking_number, first.tracking_url) == ("TRK1", "https://t.test/1")
    assert str(first.total) == "900.00" and first.currency == "BDT" and first.customer_ref == "store"
    assert first.store_created_at == datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    assert (second.status, second.fulfillment_status) == ("cancelled", "cancelled")
    assert (third.fulfillment_status, third.external_status_text) == ("processing", "Mystery")
    assert await items_of(first.id) == [("Red T-Shirt", 2, "450.00")]
    product_link = await raw_row(first.id)
    assert product_link["id"] is not None


async def test_resync_is_idempotent_and_updates_changed_orders(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1"), store_order("A-2")]
    await sync_orders(client, world)
    world.state.feed = [
        store_order("A-1", "Dispatched", tracking={"number": "TRK1", "url": None}),
        store_order("A-2"),
    ]

    again = await sync_orders(client, world)
    third = await sync_orders(client, world)

    assert again.json()["created"] == 0 and again.json()["updated"] == 2 and third.json()["updated"] == 2
    orders = await all_orders()
    assert len(orders) == 2
    assert (orders[0].fulfillment_status, orders[0].tracking_number) == ("shipped", "TRK1")
    assert orders[1].fulfillment_status == "processing"


async def test_item_lists_are_replaced_together_with_the_order(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    await sync_orders(client, world)
    new_lines = [
        {"sku_id": "4", "title": "Blue Cap", "qty": 1, "price_cents": 25000},
        {"sku_id": "gone", "title": "Retired Item", "qty": 3, "price_cents": 100},
    ]
    world.state.feed = [store_order("A-1", lines=new_lines, total_cents=25300)]

    await sync_orders(client, world)

    (order,) = await all_orders()
    assert await items_of(order.id) == [("Blue Cap", 1, "250.00"), ("Retired Item", 3, "1.00")]
    async with SessionFactory() as session:
        links = dict((await session.execute(text("SELECT product_name, product_id IS NOT NULL FROM order_items"))).all())
    assert links == {"Blue Cap": True, "Retired Item": False}  # only catalog products are linked


async def test_an_update_without_items_or_contact_keeps_what_we_have(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    await sync_orders(client, world)
    world.state.feed = [{"number": "A-1", "status": "Delivered"}]

    await sync_orders(client, world)

    (order,) = await all_orders()
    assert order.fulfillment_status == "delivered" and str(order.total) == "900.00"
    assert order.customer_phone_encrypted and order.customer_phone_hash
    assert len(await items_of(order.id)) == 1 and order.payment_status == "unpaid"


async def test_a_new_order_without_a_total_or_items_is_skipped(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [{"number": "A-1", "status": "Pending"}, store_order("A-2")]

    response = await sync_orders(client, world)

    assert response.json()["created"] == 1 and response.json()["skipped"] == 1


async def test_orders_of_two_tenants_with_the_same_number_stay_separate(client: AsyncClient, store: Any) -> None:
    first = await build_world(client, store, "acme")
    second = await build_world(client, store, "globex")
    first.state.feed = [store_order("A-1", "Dispatched")]
    second.state.feed = [store_order("A-1", "Delivered")]
    store(first.state.handler())  # the fixture serves one store at a time
    await sync_orders(client, first)
    store(second.state.handler())
    await sync_orders(client, second)

    mine = (await client.get("/api/v1/orders", headers=bearer(first.issued))).json()
    theirs = (await client.get("/api/v1/orders", headers=bearer(second.issued))).json()

    assert [o["fulfillment_status"] for o in mine] == ["shipped"]
    assert [o["fulfillment_status"] for o in theirs] == ["delivered"]


async def test_the_store_order_id_is_unique_per_tenant_in_the_database(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    await sync_orders(client, world)

    with pytest.raises(IntegrityError):
        async with SessionFactory() as session:
            session.add(Order(tenant_id=world.tenant_id, customer_ref="x", total=1, external_order_id="A-1"))
            await session.commit()
    async with SessionFactory() as session:  # unset ids never conflict
        session.add_all([Order(tenant_id=world.tenant_id, customer_ref="x", total=1) for _ in range(2)])
        await session.commit()


# --- chat orders meet the store feed ---------------------------------------------------------


async def test_a_chat_order_is_updated_by_the_feed_not_duplicated(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())  # the store answered order_id "S-1"
    world.state.feed = [store_order("S-1", "Dispatched", tracking={"number": "TRK7", "url": None})]

    response = await sync_orders(client, world)

    assert response.json()["created"] == 0 and response.json()["updated"] == 1
    (order,) = await all_orders()
    assert order.id == placed.order_id and order.source == "chat" and order.customer_ref == "cust-0001-abcdefgh"
    assert (order.fulfillment_status, order.tracking_number, order.external_order_id) == ("shipped", "TRK7", "S-1")
    assert order.push_attempts == 1


async def test_a_chat_order_is_matched_by_the_echoed_reference(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = lambda request: httpx.Response(200, json={})  # the store did not return an id
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())
    assert (await all_orders())[0].external_order_id is None
    world.state.feed = [store_order("WEB-5001", "Delivered", ref=str(placed.order_id))]

    await sync_orders(client, world)
    await sync_orders(client, world)

    (order,) = await all_orders()
    assert order.id == placed.order_id and order.external_order_id == "WEB-5001"
    assert order.fulfillment_status == "delivered" and order.source == "chat"


async def test_a_failed_chat_order_becomes_confirmed_when_it_appears_in_the_store(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = lambda request: httpx.Response(503)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())
    world.state.feed = [store_order("WEB-1", "Pending", ref=str(placed.order_id))]

    await sync_orders(client, world)

    (order,) = await all_orders()
    assert order.status == "confirmed" and order.failure_reason is None and order.next_push_at is None


# --- pagination, incremental reads, failures -------------------------------------------------


async def test_pages_are_followed(client: AsyncClient, store: Any) -> None:
    world = await build_world(
        client, store, orders_pagination={"type": "page", "page_param": "page", "size_param": "per_page", "page_size": 2}
    )
    pages = {"1": [store_order("A-1"), store_order("A-2")], "2": [store_order("A-3")]}
    seen: list[str] = []

    def paged(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url.params))
        return httpx.Response(200, json=feed(*pages.get(request.url.params.get("page", "1"), [])))

    store(_with_feed(world, paged))

    response = await sync_orders(client, world)

    assert response.json() == {"created": 3, "updated": 0, "skipped": 0, "pages": 3, "complete": True}  # the empty third page ends the read
    assert any("per_page=2" in s for s in seen)


def _with_feed(world: World, feed_handler: Any) -> Any:
    """The world's store, with the orders feed served by `feed_handler`."""
    base = world.state.handler()

    def handler(request: httpx.Request) -> httpx.Response:
        return feed_handler(request) if request.url.path == FEED_PATH else base(request)

    return handler


async def test_incremental_param_is_sent_only_after_a_previous_sync(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, orders_updated_since_param="updated_since")
    queries: list[dict[str, str]] = []

    def record(request: httpx.Request) -> httpx.Response:
        queries.append(dict(request.url.params))
        return httpx.Response(200, json=feed(store_order("A-1")))

    store(_with_feed(world, record))

    await sync_orders(client, world)
    await sync_orders(client, world)

    assert "updated_since" not in queries[0]
    stamp = datetime.fromisoformat(queries[1]["updated_since"].replace("Z", "+00:00"))
    assert abs(datetime.now(UTC) - stamp) < timedelta(minutes=2) and queries[1]["updated_since"].endswith("Z")


async def test_an_incomplete_read_does_not_advance_the_incremental_cursor(client: AsyncClient, store: Any) -> None:
    world = await build_world(
        client, store, orders_updated_since_param="since",
        orders_pagination={"type": "page", "page_param": "page", "page_size": 1},
    )  # fmt: skip

    def flaky(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("page", "1") == "1":
            return httpx.Response(200, json=feed(store_order("A-1")))
        return httpx.Response(500)

    store(_with_feed(world, flaky))

    response = await sync_orders(client, world)

    assert response.json()["complete"] is False and response.json()["created"] == 1
    async with SessionFactory() as session:
        integration = await session.scalar(select(Integration))
        run = await session.scalar(select(SyncRun).where(SyncRun.kind == "orders"))
    assert integration.last_orders_sync_at is None and "Partial sync" in (integration.last_orders_sync_error or "")  # type: ignore[union-attr]
    assert run.status == "partial"  # type: ignore[union-attr]


async def test_store_failure_is_a_502_recorded_on_the_integration_and_the_run(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    store(_with_feed(world, lambda request: httpx.Response(500)))

    response = await sync_orders(client, world)

    assert response.status_code == 502
    async with SessionFactory() as session:
        integration = await session.scalar(select(Integration))
        run = await session.scalar(select(SyncRun).where(SyncRun.kind == "orders"))
    assert integration.last_orders_sync_error and integration.orders_sync_failure_count == 1  # type: ignore[union-attr]
    assert (run.status, run.trigger) == ("failed", "manual")  # type: ignore[union-attr]


async def test_a_missing_order_list_is_reported(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    store(_with_feed(world, lambda request: httpx.Response(200, json={"data": {"nothing": []}})))

    response = await sync_orders(client, world)

    assert response.status_code == 502 and "No order list" in response.json()["detail"]


async def test_sync_requires_a_configured_feed(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(lambda request: httpx.Response(200, json={}))
    await client.put(f"{API}", json=integration_body(), headers=bearer(issued))

    response = await client.post(f"{API}/orders/sync", headers=bearer(issued))

    assert response.status_code == 409


async def test_sync_runs_can_be_filtered_by_kind(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    await sync_orders(client, world)

    everything = (await client.get(f"{API}/sync-runs", headers=bearer(world.issued))).json()
    orders = (await client.get(f"{API}/sync-runs?kind=orders", headers=bearer(world.issued))).json()
    products = (await client.get(f"{API}/sync-runs?kind=products", headers=bearer(world.issued))).json()
    bad = await client.get(f"{API}/sync-runs?kind=nope", headers=bearer(world.issued))

    assert {r["kind"] for r in everything} == {"products", "orders"}
    assert [r["kind"] for r in orders] == ["orders"] and orders[0]["counts"]["created"] == 1
    assert [r["kind"] for r in products] == ["products"] and bad.status_code == 422


# --- configuration ---------------------------------------------------------------------------


async def test_the_orders_settings_round_trip_and_put_is_a_full_replace(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(lambda request: httpx.Response(200, json={}))
    body = integration_body(
        orders_sync_url="https://store.test/feed/orders", orders_mapping=ORDERS_MAPPING,
        orders_pagination={"type": "page"}, orders_sync_interval_minutes=30, orders_updated_since_param="since",
        validate_url="https://store.test/validate",
    )  # fmt: skip

    saved = (await client.put(API, json=body, headers=bearer(issued))).json()
    cleared = (await client.put(API, json=integration_body(), headers=bearer(issued))).json()

    assert saved["orders_sync_url"] == "https://store.test/feed/orders" and saved["orders_mapping"]["id"] == "number"
    assert saved["orders_pagination"] == {"type": "page", "page_param": "page", "page_size": 100, "start_page": 1,
                                          "offset_param": "offset", "limit_param": "limit", "link_header": False,
                                          "max_pages": 200, "max_items": 100000}  # fmt: skip
    assert saved["orders_sync_interval_minutes"] == 30 and saved["next_orders_sync_at"] is not None
    assert saved["orders_updated_since_param"] == "since" and saved["validate_url"] == "https://store.test/validate"
    for field in ("orders_sync_url", "orders_mapping", "orders_pagination", "orders_sync_interval_minutes",
                  "orders_updated_since_param", "validate_url", "next_orders_sync_at"):  # fmt: skip
        assert cleared[field] is None


@pytest.mark.parametrize(
    "extra",
    [
        {"orders_sync_url": "https://store.test/feed"},  # needs a mapping
        {"orders_sync_interval_minutes": 30},  # needs a url
        {"orders_sync_url": "https://store.test/f", "orders_mapping": {"nope": 1}},
        {"orders_sync_url": "https://store.test/f", "orders_mapping": {"status_map": {"x": "lost"}}},
        {"orders_sync_url": "https://store.test/f", "orders_mapping": {}, "orders_sync_interval_minutes": 2},
        {"orders_updated_since_param": "bad param!"},
    ],
)
async def test_invalid_orders_settings_are_rejected(client: AsyncClient, extra: dict[str, Any]) -> None:
    issued = await make_tenant("acme")

    response = await client.put(API, json=integration_body(**extra), headers=bearer(issued))

    assert response.status_code == 422


async def test_private_orders_feed_urls_are_refused(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.put(
        API, json=integration_body(orders_sync_url="http://127.0.0.1/orders", orders_mapping={}), headers=bearer(issued)
    )

    assert response.status_code == 422


# --- scheduler -------------------------------------------------------------------------------


async def test_orders_are_due_separately_from_products(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, orders_sync_interval_minutes=15)
    world.state.feed = [store_order("A-1")]
    now = datetime.now(UTC) + timedelta(minutes=1)

    async with SessionFactory() as session:
        products_due = await sync_scheduler.claim_due_tenants(session, now, kind="products")
    async with SessionFactory() as session:
        orders_due = await sync_scheduler.claim_due_tenants(session, now, kind="orders")
    async with SessionFactory() as session:
        again = await sync_scheduler.claim_due_tenants(session, now, kind="orders")

    assert products_due == [] and orders_due == [world.tenant_id] and again == []


async def test_a_scheduled_orders_sync_imports_and_reschedules(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, orders_sync_interval_minutes=15)
    world.state.feed = [store_order("A-1")]

    ran = await sync_scheduler.run_due_once(
        runner=sync_scheduler.sync_tenant_orders, kind="orders", now=datetime.now(UTC) + timedelta(minutes=1)
    )

    assert ran == 1 and len(await all_orders()) == 1
    async with SessionFactory() as session:
        integration = await session.scalar(select(Integration))
        run = await session.scalar(select(SyncRun).where(SyncRun.kind == "orders"))
    assert integration.next_orders_sync_at > datetime.now(UTC) + timedelta(minutes=10)  # type: ignore[union-attr]
    assert integration.last_orders_sync_at is not None and run.trigger == "scheduled"  # type: ignore[union-attr]


# --- retention at import ---------------------------------------------------------------------


async def test_orders_older_than_the_retention_are_imported_without_contact_details(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    async with SessionFactory() as session:
        await session.execute(text("UPDATE tenants SET pii_retention_days = 30"))
        await session.commit()
    recent = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    old = (datetime.now(UTC) - timedelta(days=90)).isoformat()
    world.state.feed = [store_order("NEW", created=recent), store_order("OLD", created=old)]

    await sync_orders(client, world)
    await sync_orders(client, world)

    old_order, new_order = await all_orders()  # sorted by external id: NEW < OLD
    old_order, new_order = new_order, old_order
    assert old_order.customer_phone_encrypted is None and old_order.customer_phone_hash is None
    assert old_order.pii_erased_at is not None and str(old_order.total) == "900.00"
    assert new_order.customer_phone_encrypted is not None and new_order.pii_erased_at is None


async def test_erased_orders_do_not_get_their_contact_details_back(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    await sync_orders(client, world)
    async with SessionFactory() as session:
        await session.execute(
            text(
                "UPDATE orders SET customer_phone_encrypted = NULL, customer_phone_hash = NULL, "
                "customer_name_encrypted = NULL, customer_email_encrypted = NULL, customer_email_hash = NULL, "
                "shipping_address_encrypted = NULL, pii_erased_at = now()"
            )
        )
        await session.commit()

    await sync_orders(client, world)

    (order,) = await all_orders()
    assert order.customer_phone_encrypted is None and order.customer_name_encrypted is None


# --- preview ---------------------------------------------------------------------------------


def preview_body(**overrides: Any) -> dict[str, Any]:
    return {
        "orders_sync_url": "https://store.test/feed/orders", "use_saved_token": True,
        "mapping": ORDERS_MAPPING, **overrides,
    }  # fmt: skip


async def test_preview_parses_the_first_page_masks_contacts_and_writes_nothing(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1", "Dispatched"), store_order("A-2"), {"status": "x"}]

    response = await client.post(f"{API}/orders/preview", json=preview_body(), headers=bearer(world.issued))

    body = response.json()
    assert response.status_code == 200 and body["detected_items_count"] == 3 and body["http_status"] == 200
    first = body["parsed"][0]
    assert (first["external_id"], first["fulfillment_status"], first["total"]) == ("A-1", "shipped", "900.00")
    assert first["customer_phone"] == "+8**********78" and first["customer_email"] == "r***@example.com"
    assert first["customer_name"] == "R*** U***" and first["shipping_address"] == "…, 1207"
    assert body["coverage"]["customer_phone"] == {"present": 2, "total": 3}
    assert any("skipped" in w for w in body["warnings"])
    dumped = json.dumps(body)
    for secret in ("Rahim", "+8801712345678", "Rahim@Example.com", "House 1"):
        assert secret not in dumped
    assert await all_orders() == []


async def test_preview_warns_about_a_wrong_items_path_and_missing_contacts(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    wrong = {**ORDERS_MAPPING, "items_path": "data.nothing"}
    bare = {"items_path": "data.orders", "id": "number"}

    lost = await client.post(f"{API}/orders/preview", json=preview_body(mapping=wrong), headers=bearer(world.issued))
    thin = await client.post(f"{API}/orders/preview", json=preview_body(mapping=bare), headers=bearer(world.issued))

    assert "No order list found" in lost.json()["warnings"][0] and "data.orders" in lost.json()["warnings"][0]
    assert any("phone or email" in w for w in thin.json()["warnings"])


async def test_preview_with_an_explicit_token_and_unsafe_urls(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]

    explicit = await client.post(
        f"{API}/orders/preview", json=preview_body(use_saved_token=False, auth_token="Bearer store-token"), headers=bearer(world.issued)
    )
    anonymous = await client.post(
        f"{API}/orders/preview", json=preview_body(use_saved_token=False), headers=bearer(world.issued)
    )

    assert explicit.status_code == 200 and anonymous.status_code == 502


async def test_preview_refuses_private_urls(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.post(
        f"{API}/orders/preview", json=preview_body(orders_sync_url="http://127.0.0.1/o"), headers=bearer(issued)
    )

    assert response.status_code == 422


async def test_preview_masks_the_raw_sample_too(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]

    sample = (await client.post(f"{API}/orders/preview", json=preview_body(), headers=bearer(world.issued))).json()["sample_raw"]

    first = sample[0]
    assert first["customer"] == {"name": "[masked]", "phone": "[masked]", "email": "[masked]"}
    assert first["ship"] == {"line1": "[masked]", "city": "[masked]", "zip": "[masked]"}
    assert first["number"] == "A-1" and first["lines"][0]["title"] == "Red T-Shirt"


async def test_admin_can_sync_and_preview_orders_and_it_is_audited(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("A-1")]
    base = f"/api/v1/admin/tenants/{world.tenant_id}/integration"

    synced = await client.post(f"{base}/orders/sync", headers=admin())
    preview = await client.post(f"{base}/orders/preview", json=preview_body(), headers=admin())
    runs = await client.get(f"{base}/sync-runs?kind=orders", headers=admin())

    assert synced.json()["created"] == 1 and preview.status_code == 200 and len(runs.json()) == 1
    audit = (await client.get("/api/v1/admin/audit?action=integration.orders_sync", headers=admin())).json()
    assert audit["total"] == 1


async def test_upsert_is_idempotent_at_the_service_level(client: AsyncClient, store: Any) -> None:
    from app.integrations.orders_extract import extract_orders
    from app.integrations.orders_mapping import OrdersMappingSpec

    world = await build_world(client, store)
    report = extract_orders([store_order("A-1"), store_order("A-1", "Delivered")], OrdersMappingSpec.model_validate(ORDERS_MAPPING))

    for _ in range(3):
        async with SessionFactory() as session:
            await order_import.upsert_orders(session, world.tenant_id, report.orders)
            await session.commit()

    (order,) = await all_orders()
    assert order.fulfillment_status == "delivered" and len(await items_of(order.id)) == 1
