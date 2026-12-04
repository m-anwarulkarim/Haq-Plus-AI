from collections.abc import Callable
from typing import Any

import httpx

from app.db.session import SessionFactory
from app.services.tenant_service import IssuedKeys, create_tenant_with_key

STORE_TOKEN = "Bearer store-token"  # noqa: S105
MAPPING = {"items_path": "data.products", "id": "id", "name": "title", "price": "cost"}

StoreHandler = Callable[[httpx.Request], httpx.Response]


async def make_tenant(slug: str = "acme") -> IssuedKeys:
    async with SessionFactory() as session:
        return await create_tenant_with_key(session, slug.title(), slug)


def bearer(issued: IssuedKeys) -> dict[str, str]:
    return {"Authorization": f"Bearer {issued.secret_key}"}


def storefront(issued: IssuedKeys) -> dict[str, str]:
    return {"X-Public-Key": issued.public_key}


def integration_body(**overrides: Any) -> dict[str, Any]:
    body = {
        "products_url": "https://store.test/products",
        "orders_url": "https://store.test/orders",
        "auth_token": STORE_TOKEN,
        "products_mapping": MAPPING,
    }
    return {**body, **overrides}


def catalog(*products: dict[str, Any]) -> StoreHandler:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != STORE_TOKEN:
            return httpx.Response(401)
        return httpx.Response(200, json={"data": {"products": list(products)}})

    return handler


ADMIN_SECRET = "test-admin-secret-0123456789abcdef"  # matches conftest's ADMIN_SECRET env


def admin() -> dict[str, str]:
    return {"Authorization": f"Bearer {ADMIN_SECRET}"}


async def make_order(
    tenant_id: Any,
    *,
    status: str = "confirmed",
    total: str = "100.00",
    currency: str = "BDT",
    customer_ref: str = "cust-0001-abcdefgh",
    items: tuple[tuple[str, int, str], ...] = (("Red T-Shirt", 1, "100.00"),),
    failure_reason: str | None = None,
    created_at: Any = None,
) -> Any:
    from decimal import Decimal

    from app.models import Order, OrderItem

    async with SessionFactory() as session:
        order = Order(
            tenant_id=tenant_id,
            customer_ref=customer_ref,
            status=status,
            total=Decimal(total),
            currency=currency,
            failure_reason=failure_reason,
            items=[
                OrderItem(product_name=name, quantity=qty, unit_price=Decimal(price))
                for name, qty, price in items
            ],
        )
        if created_at is not None:
            order.created_at = created_at
        session.add(order)
        await session.commit()
        return order
