import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from httpx import AsyncClient

from app.db.session import SessionFactory
from app.models import Conversation, Order, OrderItem
from tests.helpers import bearer, make_tenant


async def add_order(
    tenant_id: uuid.UUID,
    *,
    status: str = "confirmed",
    total: str = "100.00",
    age: timedelta = timedelta(0),
    failure_reason: str | None = None,
) -> uuid.UUID:
    async with SessionFactory() as session:
        order = Order(
            tenant_id=tenant_id,
            customer_ref="c1",
            status=status,
            total=Decimal(total),
            currency="BDT",
            failure_reason=failure_reason,
            created_at=datetime.now(UTC) - age,
            items=[OrderItem(product_name="Tee", quantity=1, unit_price=Decimal(total))],
        )
        session.add(order)
        await session.commit()
        return order.id


async def add_conversation(tenant_id: uuid.UUID, order_id: uuid.UUID | None = None) -> None:
    async with SessionFactory() as session:
        session.add(Conversation(tenant_id=tenant_id, customer_ref="c1", order_id=order_id))
        await session.commit()


async def test_orders_are_listed_newest_first_with_items_and_filterable(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await add_order(issued.tenant.id, total="10.00", age=timedelta(minutes=5))
    failed_id = await add_order(issued.tenant.id, status="failed", total="20.00", failure_reason="Store down")

    everything = await client.get("/api/v1/orders", headers=bearer(issued))
    only_failed = await client.get("/api/v1/orders?status=failed", headers=bearer(issued))
    bad_status = await client.get("/api/v1/orders?status=bogus", headers=bearer(issued))

    assert [o["total"] for o in everything.json()] == ["20.00", "10.00"]
    assert everything.json()[0]["items"][0]["product_name"] == "Tee"
    assert everything.json()[0]["reference"] == str(failed_id)[:8].upper()
    assert [o["failure_reason"] for o in only_failed.json()] == ["Store down"]
    assert bad_status.status_code == 422


async def test_orders_never_leak_across_tenants(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await add_order(acme.tenant.id)

    response = await client.get("/api/v1/orders", headers=bearer(other))

    assert response.json() == []


async def test_summary_reports_sales_problems_and_conversion(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    tenant_id = issued.tenant.id
    sold = await add_order(tenant_id, total="300.00")
    await add_order(tenant_id, total="200.00")
    await add_order(tenant_id, total="999.00", age=timedelta(days=30))
    await add_order(tenant_id, status="pending", total="50.00")
    await add_order(tenant_id, status="failed", total="75.00", failure_reason="Store down")
    await add_conversation(tenant_id, sold)
    await add_conversation(tenant_id)

    response = await client.get("/api/v1/analytics/summary", headers=bearer(issued))

    body = response.json()
    assert response.status_code == 200
    assert body["currency"] == "BDT"
    assert body["today_sales"] == "500.00" and body["today_orders"] == 2
    assert body["pending_orders"] == 1 and body["failed_orders_total"] == 1
    assert body["conversations_today"] == 2 and body["conversion_rate_today"] == 0.5
    assert body["recent_problems"][0]["reason"] == "Store down"
    assert body["integration"]["configured"] is False
    assert len(body["daily_sales"]) == 7 and body["daily_sales"][-1]["orders"] == 2


async def test_summary_only_counts_the_callers_tenant(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await add_order(acme.tenant.id, total="300.00")

    response = await client.get("/api/v1/analytics/summary", headers=bearer(other))

    assert response.json()["today_sales"] == "0"
    assert response.json()["today_orders"] == 0
