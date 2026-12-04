"""Shared fixtures-as-functions for catalog/sync tests: a realistic store payload and handlers."""

from collections.abc import Callable
from typing import Any

import httpx
from httpx import AsyncClient

from tests.helpers import STORE_TOKEN, StoreHandler, bearer, integration_body

SHOP_MAPPING: dict[str, Any] = {
    "items_path": "data.items",
    "id": "id",
    "name": "name",
    "price": "price_cents",
    "price_divisor": 100,
    "currency": "currency",
    "compare_at_price": "was_cents",
    "sku": "sku",
    "brand": "brand",
    "url": "url",
    "tags": "tags",
    "stock": "stock",
    "categories": "categories",
    "category_id": "id",
    "category_name": "name",
    "category_parent": "parent_id",
    "images": "images[].url",
    "updated_at": "updated",
    "attributes": {"Fabric": "specs.fabric", "Origin": "specs.origin"},
    "variants": {
        "path": "variants",
        "id": "id",
        "sku": "sku",
        "price": "price_cents",
        "stock": "qty",
        "options": "opts",
    },
}


def shop_item(item_id: int, name: str, price_cents: int, **extra: Any) -> dict[str, Any]:
    return {
        "id": item_id,
        "name": name,
        "price_cents": price_cents,
        "currency": "BDT",
        "sku": f"SKU-{item_id}",
        "brand": "Aarong",
        "url": f"https://store.test/p/{item_id}",
        "tags": "summer, cotton",
        "stock": 12,
        "categories": [{"id": "men", "name": "Men"}, {"id": "shirts", "name": "Shirts", "parent_id": "men"}],
        "images": [{"url": f"https://img.test/{item_id}.jpg"}],
        "updated": "2026-01-02T03:04:05Z",
        "specs": {"fabric": "Linen", "origin": "Bangladesh"},
        **extra,
    }


SHIRT_VARIANTS = [
    {"id": "v-m", "sku": "SH-M", "price_cents": 260000, "qty": 3, "opts": {"size": "M", "color": "Red"}},
    {"id": "v-l", "sku": "SH-L", "qty": 0, "opts": {"size": "L", "color": "Red"}},
]


def shop_payload() -> dict[str, Any]:
    return {
        "data": {
            "items": [
                shop_item(1, "Linen Shirt", 250000, variants=SHIRT_VARIANTS, stock=None),
                shop_item(2, "Silk Scarf", 99950, was_cents=120000, stock=0, categories=[{"id": "acc", "name": "Accessories"}]),
            ]
        }
    }


def authed(payload_or_handler: Any) -> StoreHandler:
    """Wraps a JSON payload (or a request->Response callable) with the store's bearer check."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != STORE_TOKEN:
            return httpx.Response(401)
        if callable(payload_or_handler):
            return payload_or_handler(request)
        return httpx.Response(200, json=payload_or_handler)

    return handler


def by_path(routes: dict[str, Callable[[httpx.Request], httpx.Response] | Any]) -> StoreHandler:
    """Dispatches on the request path; unknown paths are 404."""

    def handler(request: httpx.Request) -> httpx.Response:
        route = routes.get(request.url.path)
        if route is None:
            return httpx.Response(404)
        return route(request) if callable(route) else httpx.Response(200, json=route)

    return authed(handler)


async def connect_shop(client: AsyncClient, store: Any, issued: Any, **overrides: Any) -> None:
    store(authed(shop_payload()))
    body = integration_body(products_mapping=SHOP_MAPPING, **overrides)
    saved = await client.put("/api/v1/integrations", json=body, headers=bearer(issued))
    assert saved.status_code == 200, saved.text


async def seeded_shop(client: AsyncClient, store: Any, issued: Any) -> dict[str, dict[str, Any]]:
    """Syncs the shop payload and returns {external_id: product json} from the tenant API."""
    await connect_shop(client, store, issued)
    synced = await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    assert synced.status_code == 200, synced.text
    listed = await client.get("/api/v1/products", headers=bearer(issued))
    return {p["external_id"]: p for p in listed.json()}
