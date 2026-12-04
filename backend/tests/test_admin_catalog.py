import uuid
from typing import Any

import httpx
from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import SessionFactory
from app.models import AuditLog, Product
from tests.helpers import STORE_TOKEN, admin, catalog, integration_body, make_tenant

ADMIN = "/api/v1/admin"
NEW_PRODUCT = {"name": "Hand-made Mug", "price": "199.50", "description": "Blue"}


async def create_product(client: AsyncClient, tenant_id: Any, **overrides: Any) -> dict[str, Any]:
    response = await client.post(
        f"{ADMIN}/tenants/{tenant_id}/products", json={**NEW_PRODUCT, **overrides}, headers=admin()
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_integration_lifecycle_never_leaks_the_token(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    url = f"{ADMIN}/tenants/{issued.tenant.id}/integration"

    empty = await client.get(url, headers=admin())
    saved = await client.put(url, json=integration_body(), headers=admin())
    fetched = await client.get(url, headers=admin())
    deleted = await client.delete(url, headers=admin())
    again = await client.delete(url, headers=admin())

    assert empty.status_code == 200 and empty.json() is None
    assert saved.status_code == 200 and fetched.json()["has_auth_token"] is True
    assert STORE_TOKEN not in saved.text + fetched.text
    assert deleted.status_code == 204 and again.status_code == 404
    async with SessionFactory() as session:
        logs = list(await session.scalars(select(AuditLog).where(AuditLog.entity_type == "integration")))
    assert [log.action for log in logs] == ["integration.save", "integration.delete"] or {
        log.action for log in logs
    } == {"integration.save", "integration.delete"}
    assert STORE_TOKEN not in " ".join(str(log.details) for log in logs)


async def test_integration_rejects_private_urls_and_unknown_tenant(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    private = await client.put(
        f"{ADMIN}/tenants/{issued.tenant.id}/integration",
        json=integration_body(products_url="http://127.0.0.1/products"),
        headers=admin(),
    )
    unknown = await client.get(f"{ADMIN}/tenants/{uuid.uuid4()}/integration", headers=admin())

    assert private.status_code == 422 and unknown.status_code == 404


async def test_sync_requires_configuration_then_syncs_and_audits(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    base = f"{ADMIN}/tenants/{issued.tenant.id}"

    unconfigured = await client.post(f"{base}/integration/sync", headers=admin())
    await client.put(f"{base}/integration", json=integration_body(), headers=admin())
    store(catalog({"id": "a", "title": "Alpha", "cost": 10}))
    synced = await client.post(f"{base}/integration/sync", headers=admin())
    store(lambda request: httpx.Response(500))
    failed = await client.post(f"{base}/integration/sync", headers=admin())

    assert unconfigured.status_code == 409
    assert synced.json() == {
        "created": 1, "updated": 0, "skipped": 0, "deactivated": 0,
        "categories": 0, "variants": 0, "pages": 1, "complete": True,
    }  # fmt: skip
    assert failed.status_code == 502
    async with SessionFactory() as session:
        syncs = list(
            await session.scalars(select(AuditLog).where(AuditLog.action == "integration.sync").order_by(AuditLog.created_at))
        )
    assert [log.details["ok"] for log in syncs] == [True, False]


async def test_manual_products_survive_store_sync(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    base = f"{ADMIN}/tenants/{issued.tenant.id}"
    await client.put(f"{base}/integration", json=integration_body(), headers=admin())
    manual = await create_product(client, issued.tenant.id)
    store(catalog({"id": "a", "title": "Alpha", "cost": 10}, {"id": manual["external_id"], "title": "Hijack", "cost": 1}))

    result = await client.post(f"{base}/integration/sync", headers=admin())
    store(catalog({"id": "a", "title": "Alpha", "cost": 10}))
    await client.post(f"{base}/integration/sync", headers=admin())
    fetched = await client.get(f"{ADMIN}/products/{manual['id']}", headers=admin())

    assert manual["is_manual"] is True and manual["external_id"].startswith("manual-")
    assert result.json()["created"] == 1  # the colliding store id is ignored
    assert fetched.json()["is_active"] is True and fetched.json()["name"] == "Hand-made Mug"
    assert fetched.json()["price"] == "199.50"


async def test_create_validates_input(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    url = f"{ADMIN}/tenants/{issued.tenant.id}/products"

    for bad in (
        {"price": "-1"},
        {"price": "1.234"},
        {"name": ""},
        {"currency": "TAKA"},
        {"image_url": "javascript:alert(1)"},
    ):
        response = await client.post(url, json={**NEW_PRODUCT, **bad}, headers=admin())
        assert response.status_code == 422, bad
    unknown = await client.post(
        f"{ADMIN}/tenants/{uuid.uuid4()}/products", json=NEW_PRODUCT, headers=admin()
    )
    assert unknown.status_code == 404


async def test_currency_is_uppercased_and_defaults_to_bdt(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    default = await create_product(client, issued.tenant.id)
    usd = await create_product(client, issued.tenant.id, currency="usd")

    assert default["currency"] == "BDT" and usd["currency"] == "USD"


async def test_patch_updates_product_and_requeues_the_image_embedding(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    product = await create_product(client, issued.tenant.id, image_url="https://img.test/a.png")
    async with SessionFactory() as session:
        row = await session.get(Product, uuid.UUID(product["id"]))
        row.image_embedding = [0.1] * 512
        await session.commit()

    same_image = await client.patch(
        f"{ADMIN}/products/{product['id']}", json={"price": "5.00"}, headers=admin()
    )
    new_image = await client.patch(
        f"{ADMIN}/products/{product['id']}",
        json={"image_url": "https://img.test/b.png", "is_active": False, "description": None},
        headers=admin(),
    )

    assert same_image.json()["has_image_embedding"] is True and same_image.json()["price"] == "5.00"
    body = new_image.json()
    assert body["has_image_embedding"] is False and body["is_active"] is False
    assert body["description"] is None
    async with SessionFactory() as session:
        entry = await session.scalar(
            select(AuditLog).where(AuditLog.action == "product.update").order_by(AuditLog.created_at.desc())
        )
    assert entry.details["image_url"] == {"old": "https://img.test/a.png", "new": "https://img.test/b.png"}


async def test_list_filters_and_searches_products(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await create_product(client, acme.tenant.id, name="Red Mug")
    hidden = await create_product(client, acme.tenant.id, name="Blue Mug", is_active=False)
    await create_product(client, other.tenant.id, name="Red Cap")

    everything = await client.get(f"{ADMIN}/products", headers=admin())
    only_acme = await client.get(f"{ADMIN}/products", params={"tenant_id": str(acme.tenant.id)}, headers=admin())
    inactive = await client.get(f"{ADMIN}/products", params={"active": "false"}, headers=admin())
    red = await client.get(f"{ADMIN}/products", params={"search": "red"}, headers=admin())
    wildcard = await client.get(f"{ADMIN}/products", params={"search": "_"}, headers=admin())
    paged = await client.get(f"{ADMIN}/products", params={"page": 2, "page_size": 2}, headers=admin())

    assert everything.json()["total"] == 3
    assert only_acme.json()["total"] == 2 and only_acme.json()["items"][0]["tenant_name"] == "Acme"
    assert [p["id"] for p in inactive.json()["items"]] == [hidden["id"]]
    assert red.json()["total"] == 2
    assert wildcard.json()["total"] == 0
    assert len(paged.json()["items"]) == 1 and paged.json()["page"] == 2


async def test_delete_product_and_not_found(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    product = await create_product(client, issued.tenant.id)

    deleted = await client.delete(f"{ADMIN}/products/{product['id']}", headers=admin())
    gone = await client.get(f"{ADMIN}/products/{product['id']}", headers=admin())
    patch_missing = await client.patch(f"{ADMIN}/products/{uuid.uuid4()}", json={"name": "x"}, headers=admin())

    assert deleted.status_code == 204 and gone.status_code == 404 and patch_missing.status_code == 404


async def test_index_status_and_index_images_for_a_tenant(client: AsyncClient) -> None:
    from app.integrations.image_embedder import get_image_embedder
    from app.main import app
    from tests.fake_embedder import ColourEmbedder

    app.dependency_overrides[get_image_embedder] = lambda: ColourEmbedder()
    issued = await make_tenant("acme")
    await create_product(client, issued.tenant.id)  # no image
    base = f"{ADMIN}/tenants/{issued.tenant.id}/products"

    status = await client.get(f"{base}/index-status", headers=admin())
    indexed = await client.post(f"{base}/index-images", headers=admin())

    assert status.json() == {"indexed": 0, "pending": 0, "failed_or_without_image": 1}
    assert indexed.json() == {"indexed": 0, "failed": 0, "remaining": 0}
