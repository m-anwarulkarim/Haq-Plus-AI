from typing import Any

import httpx
from httpx import AsyncClient
from sqlalchemy import func, select, text

from app.db.session import SessionFactory
from app.models import Category, Product, ProductCategory, ProductVariant, SyncRun
from tests.helpers import bearer, integration_body, make_tenant
from tests.helpers_catalog import (
    SHIRT_VARIANTS,
    SHOP_MAPPING,
    authed,
    by_path,
    connect_shop,
    seeded_shop,
    shop_item,
    shop_payload,
)

API = "/api/v1/integrations"


async def sync(client: AsyncClient, issued: Any) -> httpx.Response:
    return await client.post(f"{API}/sync", headers=bearer(issued))


async def scalar(statement: Any) -> Any:
    async with SessionFactory() as session:
        return await session.scalar(statement)


async def test_full_sync_stores_the_whole_product_record(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)

    shirt, scarf = products["1"], products["2"]

    assert shirt["price"] == "2500.00" and shirt["currency"] == "BDT"
    assert (shirt["sku"], shirt["brand"], shirt["url"]) == ("SKU-1", "Aarong", "https://store.test/p/1")
    assert shirt["tags"] == ["summer", "cotton"]
    assert shirt["attributes"] == {"Fabric": "Linen", "Origin": "Bangladesh"}
    assert shirt["image_url"] == "https://img.test/1.jpg"
    assert shirt["source_updated_at"].startswith("2026-01-02T03:04:05")
    assert shirt["last_synced_at"] is not None
    assert sorted(c["name"] for c in shirt["categories"]) == ["Men", "Shirts"]
    assert scarf["compare_at_price"] == "1200.00" and scarf["stock_quantity"] == 0 and scarf["in_stock"] is False
    assert scarf["price"] == "999.50"
    assert shirt["stock_quantity"] is None and shirt["in_stock"] is True  # derived from variants


async def test_variants_are_stored_with_inherited_price_and_options(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)

    variants = {v["external_id"]: v for v in products["1"]["variants"]}

    assert variants["v-m"]["price"] == "2600.00" and variants["v-m"]["options"] == {"size": "M", "color": "Red"}
    assert variants["v-m"]["stock_quantity"] == 3 and variants["v-m"]["in_stock"] is True
    assert variants["v-l"]["price"] is None and variants["v-l"]["in_stock"] is False
    assert products["2"]["variants"] == []


async def test_sync_reports_counts_and_resync_is_idempotent(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_shop(client, store, issued)

    first = await sync(client, issued)
    second = await sync(client, issued)

    assert first.json() == {
        "created": 2, "updated": 0, "skipped": 0, "deactivated": 0,
        "categories": 3, "variants": 2, "pages": 1, "complete": True,
    }  # fmt: skip
    assert second.json()["created"] == 0 and second.json()["updated"] == 2
    tenant_id = issued.tenant.id
    assert await scalar(select(func.count()).select_from(Product).where(Product.tenant_id == tenant_id)) == 2
    assert await scalar(select(func.count()).select_from(Category).where(Category.tenant_id == tenant_id)) == 3
    assert await scalar(select(func.count()).select_from(ProductVariant)) == 2
    assert await scalar(select(func.count()).select_from(ProductCategory)) == 3


async def test_category_hierarchy_and_counts(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)

    response = await client.get("/api/v1/categories", headers=bearer(issued))

    by_name = {c["name"]: c for c in response.json()}
    assert [by_name[n]["product_count"] for n in ("Men", "Shirts", "Accessories")] == [1, 1, 1]
    assert by_name["Shirts"]["parent_id"] == by_name["Men"]["id"] and by_name["Men"]["parent_id"] is None


async def test_resync_removes_stale_category_links_and_variants(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    changed = shop_payload()
    changed["data"]["items"][0]["categories"] = [{"id": "acc", "name": "Accessories"}]
    changed["data"]["items"][0]["variants"] = SHIRT_VARIANTS[:1]
    store(authed(changed))

    result = await sync(client, issued)
    listed = {p["external_id"]: p for p in (await client.get("/api/v1/products", headers=bearer(issued))).json()}

    assert result.status_code == 200
    assert [c["name"] for c in listed["1"]["categories"]] == ["Accessories"]
    variants = {v["external_id"]: v["is_active"] for v in listed["1"]["variants"]}
    assert variants == {"v-m": True, "v-l": False}


async def test_missing_products_are_deactivated_only_after_a_complete_read(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    only_scarf = shop_payload()
    only_scarf["data"]["items"] = only_scarf["data"]["items"][1:]
    store(authed(only_scarf))

    result = await sync(client, issued)

    assert result.json()["deactivated"] == 1 and result.json()["complete"] is True
    listed = {p["external_id"]: p["is_active"] for p in (await client.get("/api/v1/products", headers=bearer(issued))).json()}
    assert listed == {"1": False, "2": True}


async def test_an_empty_catalog_never_mass_deactivates(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    store(authed({"data": {"items": []}}))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/products", headers=bearer(issued))).json()

    assert result.status_code == 200 and result.json()["deactivated"] == 0
    assert all(p["is_active"] for p in listed)


async def test_a_wrong_items_path_fails_instead_of_deactivating(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    store(authed({"unexpected": {"shape": True}}))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/products", headers=bearer(issued))).json()
    state = (await client.get(API, headers=bearer(issued))).json()

    assert result.status_code == 502 and "No product list found" in result.json()["detail"]
    assert all(p["is_active"] for p in listed)
    assert "No product list found" in state["last_sync_error"]


async def test_a_feed_of_only_invalid_items_fails_and_keeps_products(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    store(authed({"data": {"items": [{"id": 1}, {"id": 2, "name": "No price"}]}}))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/products", headers=bearer(issued))).json()

    assert result.status_code == 502 and "field mapping" in result.json()["detail"]
    assert all(p["is_active"] for p in listed)


def paged_store(failing_page: int | None = None, pages: int = 2):
    """Two products per page; `failing_page` answers HTTP 503."""

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params.get("page", "1"))
        if page == failing_page:
            return httpx.Response(503)
        if page > pages:
            return httpx.Response(200, json={"data": {"items": []}})
        first = (page - 1) * 2
        return httpx.Response(
            200,
            json={"data": {"items": [shop_item(first + 1, f"Item {first + 1}", 1000), shop_item(first + 2, f"Item {first + 2}", 2000)]}},
        )

    return authed(handler)


PAGED = {"pagination": {"type": "page", "page_size": 2, "size_param": "per_page"}}


async def test_paginated_sync_reads_every_page(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(paged_store())
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, **PAGED), headers=bearer(issued))

    result = await sync(client, issued)

    assert result.json()["created"] == 4 and result.json()["complete"] is True and result.json()["pages"] == 3


async def test_a_failing_later_page_is_partial_and_never_deactivates(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(paged_store())
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, **PAGED), headers=bearer(issued))
    await sync(client, issued)
    store(paged_store(failing_page=2))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/products", headers=bearer(issued))).json()
    runs = (await client.get(f"{API}/sync-runs", headers=bearer(issued))).json()
    state = (await client.get(API, headers=bearer(issued))).json()

    assert result.status_code == 200
    assert result.json()["complete"] is False and result.json()["deactivated"] == 0
    assert len(listed) == 4 and all(p["is_active"] for p in listed)
    assert runs[0]["status"] == "partial" and "HTTP 503" in runs[0]["error"]
    assert "Partial sync" in state["last_sync_error"]


async def test_the_page_cap_makes_the_read_partial(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(paged_store())
    capped = {"pagination": {"type": "page", "page_size": 2, "max_pages": 1}}
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, **PAGED), headers=bearer(issued))
    await sync(client, issued)
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, **capped), headers=bearer(issued))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/products", headers=bearer(issued))).json()

    assert result.json()["complete"] is False and result.json()["deactivated"] == 0
    assert len(listed) == 4 and all(p["is_active"] for p in listed)


async def test_a_pagination_link_to_another_host_is_refused(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(200, json={"data": {"items": [shop_item(1, "A", 100)]}, "next": "https://evil.test/x"})

    store(authed(handler))
    body = integration_body(products_mapping=SHOP_MAPPING, pagination={"type": "next_url", "next_url_path": "next"})
    await client.put(API, json=body, headers=bearer(issued))

    result = await sync(client, issued)

    assert result.json()["complete"] is False and result.json()["created"] == 1
    assert requested == ["https://store.test/products"]


async def test_sync_runs_record_every_attempt_without_secrets(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_shop(client, store, issued)
    await sync(client, issued)
    store(lambda request: httpx.Response(500))
    await sync(client, issued)

    runs = (await client.get(f"{API}/sync-runs?limit=5", headers=bearer(issued))).json()

    assert [(r["status"], r["trigger"], r["kind"]) for r in runs] == [("failed", "manual", "products"), ("success", "manual", "products")]
    assert runs[1]["counts"]["created"] == 2 and runs[1]["finished_at"] is not None
    assert "HTTP 500" in runs[0]["error"]
    assert "store-token" not in str(runs)


async def test_sync_runs_are_tenant_scoped_and_limited(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await connect_shop(client, store, acme)
    for _ in range(3):
        await sync(client, acme)

    mine = await client.get(f"{API}/sync-runs?limit=2", headers=bearer(acme))
    theirs = await client.get(f"{API}/sync-runs", headers=bearer(other))
    bad = await client.get(f"{API}/sync-runs?limit=0", headers=bearer(acme))

    assert len(mine.json()) == 2 and theirs.json() == [] and bad.status_code == 422


async def test_categories_feed_supplies_names_and_hierarchy(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    mapping = {
        **SHOP_MAPPING,
        "categories": "cat_ids",
        "category_feed": {"items_path": "categories", "id": "cid", "name": "title", "parent": "up"},
    }
    item = shop_item(1, "Linen Shirt", 1000, cat_ids=["12"])
    store(
        by_path(
            {
                "/products": {"data": {"items": [item]}},
                "/categories": {"categories": [{"cid": "12", "title": "Shirts", "up": "1"}, {"cid": "1", "title": "Clothing"}, {"cid": "9", "title": "Unused"}]},
            }
        )
    )
    body = integration_body(products_mapping=mapping, categories_url="https://store.test/categories")
    saved = await client.put(API, json=body, headers=bearer(issued))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/categories", headers=bearer(issued))).json()

    assert saved.json()["categories_url"] == "https://store.test/categories"
    assert result.json()["categories"] == 3 and result.json()["complete"] is True
    by_name = {c["name"]: c for c in listed}
    assert by_name["Shirts"]["parent_id"] == by_name["Clothing"]["id"] and by_name["Shirts"]["product_count"] == 1
    assert by_name["Unused"]["product_count"] == 0


async def test_a_broken_categories_feed_makes_the_sync_partial_but_keeps_products(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    mapping = {**SHOP_MAPPING, "category_feed": {"items_path": "categories"}}
    store(by_path({"/products": shop_payload()}))
    body = integration_body(products_mapping=mapping, categories_url="https://store.test/categories")
    await client.put(API, json=body, headers=bearer(issued))

    result = await sync(client, issued)
    runs = (await client.get(f"{API}/sync-runs", headers=bearer(issued))).json()

    assert result.status_code == 200 and result.json()["created"] == 2
    assert runs[0]["status"] == "partial" and "Categories feed failed" in runs[0]["error"]


async def test_csv_feed_sync(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    csv_body = "id,name,price,stock,tags,category\n1,Mug,120.50,5,\"kitchen, gift\",Home\n2,Cap,80,0,,Fashion\n"
    store(authed(lambda request: httpx.Response(200, text=csv_body, headers={"content-type": "text/csv"})))
    mapping = {"stock": "stock", "tags": "tags", "categories": "category"}
    await client.put(API, json=integration_body(products_mapping=mapping, response_format="csv"), headers=bearer(issued))

    result = await sync(client, issued)
    listed = {p["external_id"]: p for p in (await client.get("/api/v1/products", headers=bearer(issued))).json()}

    assert result.json()["created"] == 2
    assert listed["1"]["price"] == "120.50" and listed["1"]["tags"] == ["kitchen", "gift"]
    assert listed["1"]["stock_quantity"] == 5 and listed["2"]["in_stock"] is False
    assert [c["name"] for c in listed["1"]["categories"]] == ["Home"]


async def test_xml_feed_sync_with_a_single_product(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    xml = '<catalog><product sku="X1"><id>9</id><name>Mug</name><price>10</price></product></catalog>'
    store(authed(lambda request: httpx.Response(200, text=xml, headers={"content-type": "application/xml"})))
    mapping = {"items_path": "catalog.product", "sku": "@sku"}
    await client.put(API, json=integration_body(products_mapping=mapping, response_format="xml"), headers=bearer(issued))

    result = await sync(client, issued)
    listed = (await client.get("/api/v1/products", headers=bearer(issued))).json()

    assert result.json()["created"] == 1 and listed[0]["sku"] == "X1"


async def test_sync_never_touches_manual_products_or_other_tenants(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await seeded_shop(client, store, acme)
    await connect_shop(client, store, other)
    await sync(client, other)
    store(authed({"data": {"items": [shop_item(2, "Silk Scarf", 99950)]}}))

    await sync(client, acme)
    theirs = (await client.get("/api/v1/products", headers=bearer(other))).json()

    assert len(theirs) == 2 and all(p["is_active"] for p in theirs)
    assert await scalar(select(func.count()).select_from(Category).where(Category.tenant_id == other.tenant.id)) == 3


async def test_changed_image_invalidates_the_embedding_only_when_the_url_changes(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    async with SessionFactory() as session:
        await session.execute(text("UPDATE products SET image_embedding = array_fill(0.1::real, ARRAY[512])::vector"))
        await session.commit()

    await sync(client, issued)
    kept = await scalar(select(func.count()).select_from(Product).where(Product.image_embedding.is_not(None)))
    changed = shop_payload()
    changed["data"]["items"][0]["images"] = [{"url": "https://img.test/new.jpg"}]
    store(authed(changed))
    await sync(client, issued)
    after = await scalar(select(func.count()).select_from(Product).where(Product.image_embedding.is_not(None)))

    assert kept == 2 and after == 1


async def test_failed_runs_do_not_leave_a_running_row(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_shop(client, store, issued)
    store(authed({"nothing": 1}))

    await sync(client, issued)

    assert await scalar(select(func.count()).select_from(SyncRun).where(SyncRun.status == "running")) == 0
