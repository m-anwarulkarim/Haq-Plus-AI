import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import SessionFactory
from app.models import AuditLog, ProductVariant
from tests.helpers import admin, bearer, make_tenant
from tests.helpers_catalog import seeded_shop

ADMIN = "/api/v1/admin"


async def listed(client: AsyncClient, issued: Any, **params: Any) -> list[dict[str, Any]]:
    response = await client.get("/api/v1/products", params=params, headers=bearer(issued))
    assert response.status_code == 200, response.text
    return response.json()


def names(products: list[dict[str, Any]]) -> list[str]:
    return sorted(p["name"] for p in products)


async def test_product_list_filters(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)

    assert names(await listed(client, issued, category="Shirts")) == ["Linen Shirt"]
    assert names(await listed(client, issued, category="men")) == ["Linen Shirt"]  # case-insensitive
    assert names(await listed(client, issued, category="Accessories")) == ["Silk Scarf"]
    assert await listed(client, issued, category="Nope") == []
    assert names(await listed(client, issued, in_stock="true")) == ["Linen Shirt"]
    assert names(await listed(client, issued, in_stock="false")) == ["Silk Scarf"]
    assert names(await listed(client, issued, min_price="1000")) == ["Linen Shirt"]
    assert names(await listed(client, issued, max_price="1000")) == ["Silk Scarf"]
    assert names(await listed(client, issued, min_price="999.50", max_price="999.50")) == ["Silk Scarf"]
    assert names(await listed(client, issued, search="SKU-2")) == ["Silk Scarf"]
    assert names(await listed(client, issued, search="aarong")) == ["Linen Shirt", "Silk Scarf"]
    assert names(await listed(client, issued, query="scarf")) == ["Silk Scarf"]
    assert await listed(client, issued, search="%") == []


async def test_category_filter_accepts_ids_and_includes_subcategories(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    categories = {c["name"]: c for c in (await client.get("/api/v1/categories", headers=bearer(issued))).json()}

    by_id = await listed(client, issued, category=categories["Accessories"]["id"])

    assert names(by_id) == ["Silk Scarf"]
    assert names(await listed(client, issued, category="Men")) == ["Linen Shirt"]


async def test_filter_validation(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    for params in ({"min_price": "-1"}, {"max_price": "abc"}, {"in_stock": "maybe"}, {"limit": "0"}):
        response = await client.get("/api/v1/products", params=params, headers=bearer(issued))
        assert response.status_code == 422, params


async def test_catalog_reads_are_tenant_isolated(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    products = await seeded_shop(client, store, acme)

    assert await listed(client, other) == []
    assert await listed(client, other, category="Shirts") == []
    assert (await client.get("/api/v1/categories", headers=bearer(other))).json() == []
    assert products["1"]["variants"]


async def test_categories_endpoint_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/categories")).status_code == 401
    assert (await client.get(f"{ADMIN}/categories?tenant_id={uuid.uuid4()}")).status_code == 401


async def test_admin_lists_products_with_details_and_filters(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    other = await make_tenant("other")
    await seeded_shop(client, store, issued)
    await seeded_shop(client, store, other)

    everything = await client.get(f"{ADMIN}/products", headers=admin())
    scoped = await client.get(f"{ADMIN}/products", params={"tenant_id": str(issued.tenant.id), "category": "Shirts"}, headers=admin())
    stock = await client.get(f"{ADMIN}/products", params={"tenant_id": str(issued.tenant.id), "in_stock": "false"}, headers=admin())
    price = await client.get(f"{ADMIN}/products", params={"min_price": "2000"}, headers=admin())
    sku = await client.get(f"{ADMIN}/products", params={"search": "SKU-1"}, headers=admin())
    cross_tenant_category = await client.get(f"{ADMIN}/products", params={"category": "Shirts"}, headers=admin())

    assert everything.json()["total"] == 4
    shirt = scoped.json()["items"][0]
    assert scoped.json()["total"] == 1 and shirt["sku"] == "SKU-1" and len(shirt["variants"]) == 2
    assert sorted(c["name"] for c in shirt["categories"]) == ["Men", "Shirts"]
    assert [p["name"] for p in stock.json()["items"]] == ["Silk Scarf"]
    assert price.json()["total"] == 2 and sku.json()["total"] == 2
    assert cross_tenant_category.json()["total"] == 2


async def test_admin_categories_endpoint(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    other = await make_tenant("other")
    await seeded_shop(client, store, issued)

    mine = await client.get(f"{ADMIN}/categories", params={"tenant_id": str(issued.tenant.id)}, headers=admin())
    theirs = await client.get(f"{ADMIN}/categories", params={"tenant_id": str(other.tenant.id)}, headers=admin())
    unknown = await client.get(f"{ADMIN}/categories", params={"tenant_id": str(uuid.uuid4())}, headers=admin())
    missing = await client.get(f"{ADMIN}/categories", headers=admin())

    assert len(mine.json()) == 3 and theirs.json() == []
    assert unknown.status_code == 404 and missing.status_code == 422


async def test_admin_can_edit_the_new_scalar_fields_with_an_audit_trail(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    product_id = products["2"]["id"]

    response = await client.patch(
        f"{ADMIN}/products/{product_id}",
        json={"sku": "NEW-1", "brand": "Local", "stock_quantity": 9, "in_stock": True, "tags": ["sale"],
              "attributes": {"Fabric": "Silk"}, "compare_at_price": "1500.00", "url": "https://store.test/new"},
        headers=admin(),
    )

    body = response.json()
    assert response.status_code == 200
    assert (body["sku"], body["brand"], body["stock_quantity"], body["in_stock"]) == ("NEW-1", "Local", 9, True)
    assert body["tags"] == ["sale"] and body["attributes"] == {"Fabric": "Silk"} and body["compare_at_price"] == "1500.00"
    async with SessionFactory() as session:
        entry = await session.scalar(select(AuditLog).where(AuditLog.action == "product.update"))
    assert entry is not None and entry.details["stock_quantity"] == {"old": 0, "new": 9}
    assert entry.details["sku"]["new"] == "NEW-1"


async def test_admin_product_edit_validation(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    url = f"{ADMIN}/products/{products['1']['id']}"

    for bad in ({"stock_quantity": -1}, {"compare_at_price": "-2"}, {"tags": None}, {"url": "javascript:x"}, {"sku": ""}, {"tags": ["x"] * 31}):
        response = await client.patch(url, json=bad, headers=admin())
        assert response.status_code == 422, bad
    cleared = await client.patch(url, json={"stock_quantity": None, "brand": None}, headers=admin())
    assert cleared.status_code == 200 and cleared.json()["brand"] is None


async def test_manual_product_creation_accepts_the_new_fields(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.post(
        f"{ADMIN}/tenants/{issued.tenant.id}/products",
        json={"name": "Mug", "price": "10.00", "sku": "M-1", "brand": "Local", "stock_quantity": 3, "tags": ["gift"], "attributes": {"Colour": "Blue"}},
        headers=admin(),
    )

    assert response.status_code == 201
    assert (response.json()["sku"], response.json()["stock_quantity"], response.json()["tags"]) == ("M-1", 3, ["gift"])


async def test_admin_variant_lifecycle_is_audited(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    product = products["1"]
    variant = next(v for v in product["variants"] if v["external_id"] == "v-l")

    created = await client.post(f"{ADMIN}/products/{product['id']}/variants", json={"title": "Gift wrap", "price": "50.00", "stock_quantity": 5, "options": {"extra": "wrap"}}, headers=admin())
    patched = await client.patch(f"{ADMIN}/products/{product['id']}/variants/{variant['id']}", json={"price": "2700.00", "stock_quantity": 8, "in_stock": True}, headers=admin())
    deactivated = await client.patch(f"{ADMIN}/products/{product['id']}/variants/{variant['id']}", json={"is_active": False}, headers=admin())
    deleted = await client.delete(f"{ADMIN}/products/{product['id']}/variants/{created.json()['id']}", headers=admin())
    refreshed = await client.get(f"{ADMIN}/products/{product['id']}", headers=admin())

    assert created.status_code == 201 and created.json()["external_id"].startswith("manual-")
    assert patched.json()["price"] == "2700.00" and patched.json()["stock_quantity"] == 8
    assert deactivated.json()["is_active"] is False and deleted.status_code == 204
    assert sorted(v["external_id"] for v in refreshed.json()["variants"]) == ["v-l", "v-m"]
    async with SessionFactory() as session:
        actions = [log.action for log in await session.scalars(select(AuditLog).where(AuditLog.entity_type == "product_variant").order_by(AuditLog.created_at))]
    assert actions == ["variant.create", "variant.update", "variant.update", "variant.delete"]


async def test_variant_edits_cannot_cross_products_or_tenants(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    variant = next(v for v in products["1"]["variants"] if v["external_id"] == "v-m")

    wrong_product = await client.patch(f"{ADMIN}/products/{products['2']['id']}/variants/{variant['id']}", json={"price": "1.00"}, headers=admin())
    unknown_product = await client.post(f"{ADMIN}/products/{uuid.uuid4()}/variants", json={"title": "x"}, headers=admin())
    unknown_variant = await client.delete(f"{ADMIN}/products/{products['1']['id']}/variants/{uuid.uuid4()}", headers=admin())
    invalid = await client.post(f"{ADMIN}/products/{products['1']['id']}/variants", json={"price": "5"}, headers=admin())
    negative = await client.patch(f"{ADMIN}/products/{products['1']['id']}/variants/{variant['id']}", json={"stock_quantity": -1}, headers=admin())
    null_active = await client.patch(f"{ADMIN}/products/{products['1']['id']}/variants/{variant['id']}", json={"is_active": None}, headers=admin())
    tenant_key = await client.patch(f"{ADMIN}/products/{products['1']['id']}/variants/{variant['id']}", json={"price": "1"}, headers=bearer(issued))

    assert wrong_product.status_code == 404 and unknown_product.status_code == 404 and unknown_variant.status_code == 404
    assert invalid.status_code == 422 and negative.status_code == 422 and null_active.status_code == 422
    assert tenant_key.status_code == 401  # tenant keys never reach admin routes
    async with SessionFactory() as session:
        stored = await session.get(ProductVariant, uuid.UUID(variant["id"]))
    assert stored is not None and str(stored.price) == "2600.00"


async def test_manual_variants_survive_a_resync(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    created = await client.post(f"{ADMIN}/products/{products['1']['id']}/variants", json={"title": "Engraving"}, headers=admin())

    await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    refreshed = await client.get(f"{ADMIN}/products/{products['1']['id']}", headers=admin())

    active = {v["id"]: v["is_active"] for v in refreshed.json()["variants"]}
    assert active[created.json()["id"]] is True
