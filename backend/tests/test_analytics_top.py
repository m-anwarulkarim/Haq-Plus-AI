from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from httpx import AsyncClient

from app.db.session import SessionFactory
from app.models import Category, Order, OrderItem, Product, ProductCategory
from tests.helpers import bearer, make_tenant


async def seed(tenant_id: Any) -> dict[str, Any]:
    async with SessionFactory() as session:
        shirts = Category(tenant_id=tenant_id, external_id="shirts", name="Shirts")
        caps = Category(tenant_id=tenant_id, external_id="caps", name="Caps")
        shirt = Product(tenant_id=tenant_id, external_id="1", name="Linen Shirt", price=Decimal("100"))
        cap = Product(tenant_id=tenant_id, external_id="2", name="Blue Cap", price=Decimal("30"))
        session.add_all([shirts, caps, shirt, cap])
        await session.flush()
        session.add_all(
            [
                ProductCategory(product_id=shirt.id, category_id=shirts.id),
                ProductCategory(product_id=cap.id, category_id=caps.id),
            ]
        )
        await session.commit()
        return {"shirt": shirt.id, "cap": cap.id}


async def order(tenant_id: Any, items: list[tuple[Any, str, int, str]], *, status: str = "confirmed", age: timedelta = timedelta(days=1)) -> None:
    async with SessionFactory() as session:
        session.add(
            Order(
                tenant_id=tenant_id,
                customer_ref="c1",
                status=status,
                total=Decimal("1"),
                currency="BDT",
                created_at=datetime.now(UTC) - age,
                items=[OrderItem(product_id=pid, product_name=name, quantity=qty, unit_price=Decimal(price)) for pid, name, qty, price in items],
            )
        )
        await session.commit()


async def test_top_products_and_categories_for_the_last_30_days(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    ids = await seed(issued.tenant.id)
    await order(issued.tenant.id, [(ids["shirt"], "Linen Shirt", 2, "100"), (ids["cap"], "Blue Cap", 5, "30")])
    await order(issued.tenant.id, [(ids["shirt"], "Linen Shirt", 1, "100")])
    await order(issued.tenant.id, [(ids["cap"], "Blue Cap", 50, "30")], status="failed")
    await order(issued.tenant.id, [(ids["cap"], "Blue Cap", 50, "30")], age=timedelta(days=45))

    response = await client.get("/api/v1/analytics/summary", headers=bearer(issued))

    body = response.json()
    assert [(p["name"], p["quantity"], p["revenue"]) for p in body["top_products"]] == [
        ("Blue Cap", 5, "150.00"), ("Linen Shirt", 3, "300.00"),
    ]  # fmt: skip
    assert [(c["name"], c["quantity"], c["revenue"]) for c in body["top_categories"]] == [
        ("Caps", 5, "150.00"), ("Shirts", 3, "300.00"),
    ]  # fmt: skip
    assert {"daily_sales", "integration", "today_sales"} <= set(body)  # existing fields are untouched


async def test_top_lists_are_empty_without_orders_limited_to_five_and_tenant_scoped(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    other = await make_tenant("other")
    empty = await client.get("/api/v1/analytics/summary", headers=bearer(issued))
    await order(issued.tenant.id, [(None, f"Item {i}", i + 1, "10") for i in range(7)])

    mine = await client.get("/api/v1/analytics/summary", headers=bearer(issued))
    theirs = await client.get("/api/v1/analytics/summary", headers=bearer(other))

    assert empty.json()["top_products"] == [] and empty.json()["top_categories"] == []
    assert len(mine.json()["top_products"]) == 5 and mine.json()["top_products"][0]["name"] == "Item 6"
    assert mine.json()["top_products"][0]["product_id"] is None
    assert theirs.json()["top_products"] == []
