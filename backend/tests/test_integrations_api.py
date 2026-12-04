from typing import Any

import httpx
from httpx import AsyncClient

from tests.helpers import STORE_TOKEN, bearer, catalog, integration_body, make_tenant


async def test_saved_integration_never_returns_the_token(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")

    saved = await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(issued))
    fetched = await client.get("/api/v1/integrations", headers=bearer(issued))

    assert saved.status_code == 200 and fetched.status_code == 200
    assert fetched.json()["has_auth_token"] is True
    assert STORE_TOKEN not in saved.text + fetched.text


async def test_save_rejects_private_urls_when_not_allowed(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.put(
        "/api/v1/integrations",
        json=integration_body(products_url="http://127.0.0.1/products"),
        headers=bearer(issued),
    )

    assert response.status_code == 422


async def test_sync_requires_configuration(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.post("/api/v1/integrations/sync", headers=bearer(issued))

    assert response.status_code == 409


async def test_sync_creates_updates_and_deactivates_products(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(issued))

    store(catalog({"id": "a", "title": "Alpha", "cost": 10}, {"id": "b", "title": "Beta", "cost": 20}))
    first = await client.post("/api/v1/integrations/sync", headers=bearer(issued))

    store(catalog({"id": "a", "title": "Alpha", "cost": 15}))
    second = await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    listed = await client.get("/api/v1/products", headers=bearer(issued))

    counts = {"categories": 0, "variants": 0, "pages": 1, "complete": True}
    assert first.json() == {"created": 2, "updated": 0, "skipped": 0, "deactivated": 0, **counts}
    assert second.json() == {"created": 0, "updated": 1, "skipped": 0, "deactivated": 1, **counts}
    by_id = {p["external_id"]: p for p in listed.json()}
    assert by_id["a"]["price"] == "15.00" and by_id["a"]["is_active"] is True
    assert by_id["b"]["is_active"] is False


async def test_failed_sync_returns_502_and_keeps_existing_products(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(issued))
    store(catalog({"id": "a", "title": "Alpha", "cost": 10}))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))

    store(lambda request: httpx.Response(500))
    failed = await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    status = await client.get("/api/v1/integrations", headers=bearer(issued))
    listed = await client.get("/api/v1/products", headers=bearer(issued))

    assert failed.status_code == 502
    assert status.json()["last_sync_error"]
    assert [p["is_active"] for p in listed.json()] == [True]


async def test_tenants_cannot_see_each_others_products(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(acme))
    store(catalog({"id": "a", "title": "Alpha", "cost": 10}))
    await client.post("/api/v1/integrations/sync", headers=bearer(acme))

    seen_by_other = await client.get("/api/v1/products", headers=bearer(other))
    seen_by_owner = await client.get("/api/v1/products", headers=bearer(acme))

    assert seen_by_other.json() == []
    assert len(seen_by_owner.json()) == 1
