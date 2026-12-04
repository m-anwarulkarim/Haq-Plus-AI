"""Shared helpers for webhook, order-feed, push and lookup tests."""

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx
from httpx import AsyncClient

from app.db.session import SessionFactory
from app.integrations import webhook_signing
from app.models import Conversation
from app.services import order_service
from tests.helpers import bearer, integration_body, make_tenant
from tests.helpers_catalog import SHOP_MAPPING, by_path, shop_item

ORDERS_MAPPING: dict[str, Any] = {
    "items_path": "data.orders",
    "id": "number",
    "reference": "ref",
    "status": "status",
    "payment_status": "payment",
    "total": "total_cents",
    "price_divisor": 100,
    "currency": "currency",
    "created_at": "created",
    "updated_at": "updated",
    "customer_name": "customer.name",
    "customer_phone": "customer.phone",
    "customer_email": "customer.email",
    "shipping_address": "ship",
    "tracking_number": "tracking.number",
    "tracking_url": "tracking.url",
    "items": {
        "path": "lines",
        "product_id": "sku_id",
        "name": "title",
        "quantity": "qty",
        "unit_price": "price_cents",
        "variant_id": "variant",
        "variant_label": "variant_name",
    },
    "status_map": {"Pending": "processing", "Dispatched": "shipped", "Delivered": "delivered", "Cancelled": "cancelled"},
    "payment_status_map": {"PAID": "paid", "COD": "unpaid", "PART": "partially_paid"},
}
SIMPLE_PRODUCTS = {"data": {"items": [shop_item(3, "Red T-Shirt", 45000), shop_item(4, "Blue Cap", 25000)]}}
FEED_PATH = "/feed/orders"
VALIDATE_PATH = "/validate"
PHONE = "01712345678"


def store_order(number: str, status: str = "Pending", **extra: Any) -> dict[str, Any]:
    return {
        "number": number,
        "status": status,
        "payment": "COD",
        "total_cents": 90000,
        "currency": "BDT",
        "created": "2026-03-01T10:00:00Z",
        "updated": "2026-03-01T11:00:00Z",
        "customer": {"name": "Rahim Uddin", "phone": "+8801712345678", "email": "Rahim@Example.com"},
        "ship": {"line1": "House 1, Road 2", "city": "Dhaka", "zip": "1207"},
        "tracking": {"number": None, "url": None},
        "lines": [{"sku_id": "3", "title": "Red T-Shirt", "qty": 2, "price_cents": 45000}],
        **extra,
    }


def feed(*orders: dict[str, Any]) -> dict[str, Any]:
    return {"data": {"orders": list(orders)}}


def signed_headers(secret: str, body: bytes, event_id: str | None = None, ts: int | None = None) -> dict[str, str]:
    timestamp = str(int(time.time()) if ts is None else ts)
    return {
        webhook_signing.SIGNATURE_HEADER: webhook_signing.sign(secret, timestamp, body),
        webhook_signing.TIMESTAMP_HEADER: timestamp,
        webhook_signing.EVENT_ID_HEADER: event_id or str(uuid.uuid4()),
        "Content-Type": "application/json",
    }


def envelope(event: str, data: Any, event_id: str | None = None) -> bytes:
    body: dict[str, Any] = {"event": event, "data": data}
    if event_id:
        body["event_id"] = event_id
    return json.dumps(body).encode()


async def post_event(
    client: AsyncClient, public_key: str, secret: str, event: str, data: Any, event_id: str | None = None,
    **header_overrides: Any,
) -> httpx.Response:
    event_id = event_id or str(uuid.uuid4())
    body = envelope(event, data)
    headers = {**signed_headers(secret, body, event_id), **header_overrides}
    headers = {k: v for k, v in headers.items() if v is not None}
    return await client.post(f"/api/v1/webhooks/store/{public_key}", content=body, headers=headers)


def store_routes(
    orders: list[dict[str, Any]] | Callable[[httpx.Request], httpx.Response] | None = None,
    *,
    post_orders: Callable[[httpx.Request], httpx.Response] | None = None,
    validate: Callable[[httpx.Request], httpx.Response] | None = None,
    products: Any = None,
) -> Callable[[httpx.Request], httpx.Response]:
    def default_post(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"order_id": "S-1"})

    routes: dict[str, Any] = {
        "/products": products if products is not None else SIMPLE_PRODUCTS,
        "/orders": post_orders or default_post,
    }
    if orders is not None:
        routes[FEED_PATH] = orders if callable(orders) else feed(*orders)
    if validate is not None:
        routes[VALIDATE_PATH] = validate
    return by_path(routes)


async def connect_store(
    client: AsyncClient, store: Any, issued: Any, handler: Callable[[httpx.Request], httpx.Response] | None = None,
    **overrides: Any,
) -> None:
    """Saves a full integration (catalog + orders feed + validate endpoint) and installs the store."""
    store(handler or store_routes([]))
    body = integration_body(
        products_mapping=SHOP_MAPPING,
        orders_sync_url=f"https://store.test{FEED_PATH}",
        orders_mapping=ORDERS_MAPPING,
        **overrides,
    )
    saved = await client.put("/api/v1/integrations", json=body, headers=bearer(issued))
    assert saved.status_code == 200, saved.text


async def enable_webhook(client: AsyncClient, issued: Any) -> str:
    response = await client.post("/api/v1/integrations/webhook/rotate", headers=bearer(issued))
    assert response.status_code == 200, response.text
    return response.json()["secret"]


async def new_conversation(tenant_id: Any, customer_ref: str = "cust-0001-abcdefgh") -> uuid.UUID:
    async with SessionFactory() as session:
        conversation = Conversation(tenant_id=tenant_id, customer_ref=customer_ref)
        session.add(conversation)
        await session.commit()
        return conversation.id


async def chat_order(
    tenant_id: Any, product_id: str, *, customer_ref: str = "cust-0001-abcdefgh", quantity: int = 2,
    phone: str = PHONE, name: str = "Rahim", address: str = "House 1, Road 2, Dhaka",
) -> Any:
    """Places an order exactly as the chat does (proposal -> place_order)."""
    conversation_id = await new_conversation(tenant_id, customer_ref)
    async with SessionFactory() as session:
        proposal = await order_service.build_proposal(
            session, tenant_id, [(product_id, quantity)], name, phone, address
        )
        placed = await order_service.place_order(
            session, tenant_id=tenant_id, conversation_id=conversation_id,
            customer_ref=customer_ref, proposal=proposal,
        )
    return placed, proposal, conversation_id




class StoreState:
    """A scriptable store: tests swap `push` / `validate` replies and inspect what it received."""

    def __init__(self) -> None:
        self.push: Callable[[httpx.Request], httpx.Response] = lambda r: httpx.Response(200, json={"order_id": "S-1"})
        self.validate: Callable[[httpx.Request], httpx.Response] = lambda r: httpx.Response(200, json={"ok": True})
        self.feed: list[dict[str, Any]] = []
        self.pushes: list[httpx.Request] = []
        self.validations: list[httpx.Request] = []

    def handler(self) -> Callable[[httpx.Request], httpx.Response]:
        def on_push(request: httpx.Request) -> httpx.Response:
            self.pushes.append(request)
            return self.push(request)

        def on_validate(request: httpx.Request) -> httpx.Response:
            self.validations.append(request)
            return self.validate(request)

        return store_routes(lambda r: httpx.Response(200, json=feed(*self.feed)), post_orders=on_push, validate=on_validate)


class World:
    def __init__(self, issued: Any, products: dict[str, Any], state: StoreState) -> None:
        self.issued, self.products, self.state = issued, products, state

    @property
    def tenant_id(self) -> Any:
        return self.issued.tenant.id

    def product_id(self, external_id: str = "3") -> str:
        return str(self.products[external_id])


async def build_world(client: AsyncClient, store: Any, slug: str = "acme", **overrides: Any) -> World:
    """A tenant connected to a scriptable store, with the simple catalog synced."""
    from sqlalchemy import select

    from app.models import Product

    issued = await make_tenant(slug)
    state = StoreState()
    await connect_store(client, store, issued, state.handler(), **overrides)
    synced = await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    assert synced.status_code == 200, synced.text
    async with SessionFactory() as session:
        rows = await session.execute(select(Product.external_id, Product.id).where(Product.tenant_id == issued.tenant.id))
    return World(issued, {external: pid for external, pid in rows}, state)
