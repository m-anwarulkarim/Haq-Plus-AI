import json
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update

from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import SessionFactory
from app.models import Order
from app.services import order_status
from app.services.order_lookup_view import order_view
from app.services.tracking import safe_tracking_url
from tests.helpers import make_order, make_tenant, storefront
from tests.helpers_orders import build_world, chat_order, store_order
from tests.test_chat_flow import DETAILS, seed_store, send

URL = "/api/v1/chat/orders"
MINE = "cust-owner-0000000001"
OTHER = "cust-other-0000000002"
CONTACT_WORDS = ("phone", "email", "address", "ship_to", "customer_name", "01712345678", "Road 2")


async def set_tracking(order_id: Any, number: str | None, url: str | None) -> None:
    async with SessionFactory() as session:
        await session.execute(
            update(Order).where(Order.id == order_id).values(tracking_number=number, tracking_url=url)
        )
        await session.commit()


async def fetch(client: AsyncClient, issued: Any, ref: str = MINE, **params: Any) -> Any:
    return await client.get(URL, params={"customer_ref": ref, **params}, headers=storefront(issued))


async def test_returns_own_chat_orders_with_tracking_and_no_contact_details(
    client: AsyncClient, store: Any
) -> None:
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=MINE)
    await set_tracking(placed.order_id, "TRK-9", "https://courier.test/t/9")

    response = await fetch(client, world.issued)

    assert response.status_code == 200
    [order] = response.json()
    assert order["reference"] == placed.reference
    assert order["status"] == "confirmed" and order["total"] == "900.00" and order["currency"] == "BDT"
    assert order["tracking_number"] == "TRK-9" and order["tracking_url"] == "https://courier.test/t/9"
    assert set(order) == {
        "reference", "order_number", "status", "fulfillment_status", "payment_status",
        "tracking_number", "tracking_url", "total", "currency", "updated_at",
    }  # fmt: skip
    assert order["order_number"] == "S-1"
    assert not any(word in response.text for word in CONTACT_WORDS)


@pytest.mark.parametrize(
    "bad_url",
    ["javascript:alert(1)", "data:text/html;base64,AA", "ftp://courier.test/x", "/relative/path",
     "courier.test/track", "https://", "http://courier.test/a b", "https://cou\nrier.test/x"],
)  # fmt: skip
async def test_tracking_url_is_null_unless_absolute_http_or_https(
    client: AsyncClient, bad_url: str
) -> None:
    issued = await make_tenant("acme")
    order = await make_order(issued.tenant.id, customer_ref=MINE)
    async with SessionFactory() as session:
        await session.execute(
            update(Order).where(Order.id == order.id).values(source="chat", tracking_number="T1", tracking_url=bad_url)
        )  # fmt: skip
        await session.commit()

    [shown] = (await fetch(client, issued)).json()

    assert shown["tracking_url"] is None and shown["tracking_number"] == "T1"


def test_safe_tracking_url_accepts_only_clean_http_links() -> None:
    assert safe_tracking_url("http://courier.test/t?id=1") == "http://courier.test/t?id=1"
    assert safe_tracking_url("HTTPS://Courier.test/t") == "HTTPS://Courier.test/t"
    assert safe_tracking_url(None) is None and safe_tracking_url("") is None
    assert safe_tracking_url("https://courier.test/" + "a" * 1000) is None
    assert safe_tracking_url("javascript:alert(1)") is None


async def test_other_customers_and_store_orders_never_appear(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    mine, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=MINE)
    theirs, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=OTHER)
    world.state.feed = [store_order("WEB-1", "Dispatched", tracking={"number": "T", "url": "https://t.test/1"})]
    synced = await client.post(
        "/api/v1/integrations/orders/sync", headers={"Authorization": f"Bearer {world.issued.secret_key}"}
    )
    assert synced.status_code == 200, synced.text

    mine_list = (await fetch(client, world.issued, MINE)).json()
    other_list = (await fetch(client, world.issued, OTHER)).json()
    stranger = (await fetch(client, world.issued, "cust-nobody-0000000003")).json()

    assert [o["reference"] for o in mine_list] == [mine.reference]
    assert [o["reference"] for o in other_list] == [theirs.reference]
    assert stranger == []
    assert "WEB-1" not in json.dumps(mine_list + other_list)


async def test_a_store_order_carrying_the_same_ref_is_still_hidden(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    order = await make_order(issued.tenant.id, customer_ref=MINE)
    async with SessionFactory() as session:
        await session.execute(update(Order).where(Order.id == order.id).values(source="store"))
        await session.commit()

    assert (await fetch(client, issued)).json() == []


async def test_tenant_isolation_for_the_same_customer_ref(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    rival = await make_tenant("rival")
    await make_order(acme.tenant.id, customer_ref=MINE)
    await make_order(rival.tenant.id, customer_ref=MINE, total="5.00")

    acme_orders = (await fetch(client, acme)).json()
    rival_orders = (await fetch(client, rival)).json()

    assert [o["total"] for o in acme_orders] == ["100.00"]
    assert [o["total"] for o in rival_orders] == ["5.00"]


async def test_newest_first_and_limit(client: AsyncClient) -> None:
    from datetime import UTC, datetime, timedelta

    issued = await make_tenant("acme")
    base = datetime(2026, 1, 1, tzinfo=UTC)
    for day in range(12):
        await make_order(issued.tenant.id, customer_ref=MINE, total=f"{day + 1}.00", created_at=base + timedelta(days=day))

    default = (await fetch(client, issued)).json()
    ten = (await fetch(client, issued, limit=10)).json()
    one = (await fetch(client, issued, limit=1)).json()

    assert len(default) == 5 and default[0]["total"] == "12.00" and default[-1]["total"] == "8.00"
    assert len(ten) == 10 and len(one) == 1


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 11}, {"limit": "x"}])
async def test_rejects_bad_limits(client: AsyncClient, params: dict[str, Any]) -> None:
    issued = await make_tenant("acme")

    assert (await fetch(client, issued, **params)).status_code == 422


@pytest.mark.parametrize("ref", ["short", "a" * 15, "a" * 101, "bad ref with spaces!!", "ref/with/slash/0000"])
async def test_rejects_malformed_customer_refs(client: AsyncClient, ref: str) -> None:
    issued = await make_tenant("acme")

    assert (await fetch(client, issued, ref)).status_code == 422
    assert (await client.get(URL, headers=storefront(issued))).status_code == 422


async def test_requires_a_public_key_and_rejects_suspended_tenants(client: AsyncClient) -> None:
    from tests.helpers import admin, bearer

    issued = await make_tenant("acme")

    assert (await client.get(URL, params={"customer_ref": MINE})).status_code == 401
    assert (await client.get(URL, params={"customer_ref": MINE}, headers=bearer(issued))).status_code == 401
    await client.patch(
        f"/api/v1/admin/tenants/{issued.tenant.id}", json={"is_active": False}, headers=admin()
    )
    assert (await fetch(client, issued)).status_code == 403


async def test_rate_limited_per_customer_and_per_tenant(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    issued = await make_tenant("acme")
    per_customer = SlidingWindowLimiter(2)
    per_tenant = SlidingWindowLimiter(100)
    monkeypatch.setattr(order_status, "get_order_lookup_limiter", lambda: per_customer)
    monkeypatch.setattr(order_status, "get_order_lookup_tenant_limiter", lambda: per_tenant)

    codes = [(await fetch(client, issued)).status_code for _ in range(3)]
    other = (await fetch(client, issued, OTHER)).status_code
    blocked = await fetch(client, issued)

    assert codes == [200, 200, 429] and other == 200
    assert blocked.headers["retry-after"] == "60"

    tight = SlidingWindowLimiter(1)
    monkeypatch.setattr(order_status, "get_order_lookup_tenant_limiter", lambda: tight)
    assert (await fetch(client, issued, "cust-third-0000000004")).status_code == 200
    assert (await fetch(client, issued, "cust-fourth-000000005")).status_code == 429


async def test_status_polling_does_not_spend_the_assistants_lookup_budget(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.rate_limit import get_order_lookup_limiter

    issued = await make_tenant("acme")
    limiter = SlidingWindowLimiter(3)
    monkeypatch.setattr(order_status, "get_order_lookup_limiter", lambda: limiter)
    for _ in range(3):
        await fetch(client, issued)

    assert get_order_lookup_limiter().retry_after(f"{issued.tenant.id}:{MINE}") is None


def test_assistant_order_view_never_shows_a_non_http_tracking_url() -> None:
    order = Order(tracking_number="T", tracking_url="javascript:alert(1)")
    shown = order_view(_with_defaults(order))

    assert shown["tracking_number"] == "T" and "tracking_url" not in shown


def _with_defaults(order: Order) -> Order:
    from datetime import UTC, datetime
    from decimal import Decimal

    order.id = __import__("uuid").uuid4()
    order.status = "confirmed"
    order.fulfillment_status = "shipped"
    order.payment_status = "unpaid"
    order.total = Decimal("1.00")
    order.currency = "BDT"
    order.created_at = datetime.now(UTC)
    order.items = []
    return order


async def test_chat_response_order_carries_nullable_tracking_fields(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    from tests.fake_llm import call, say

    issued = await make_tenant("acme")
    ids = await seed_store(client, store, issued)
    use_script(
        [
            call("propose_order", {"items": [{"product_id": ids["a"], "quantity": 1}], **DETAILS}),
            say("Total 450. Confirm?"),
            call("confirm_order", {}),
            say("Done!"),
        ]
    )

    first = await send(client, issued, "one red t-shirt please " + DETAILS["phone"])
    final = await send(client, issued, "yes", first.json()["conversation_id"])

    order = final.json()["order"]
    assert order["status"] == "confirmed"
    assert "tracking_number" in order and order["tracking_number"] is None
    assert "tracking_url" in order and order["tracking_url"] is None


async def test_placed_order_outcome_sanitises_tracking(client: AsyncClient) -> None:
    from app.services import order_service

    issued = await make_tenant("acme")
    order = await make_order(issued.tenant.id)
    async with SessionFactory() as session:
        row = await session.get(Order, order.id)
        assert row is not None
        row.tracking_number, row.tracking_url = "T9", "https://courier.test/9"
        good = order_service._placed(row)
        row.tracking_url = "javascript:alert(1)"
        bad = order_service._placed(row)

    assert (good.tracking_number, good.tracking_url) == ("T9", "https://courier.test/9")
    assert bad.tracking_url is None
