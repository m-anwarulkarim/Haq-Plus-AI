import json
from typing import Any

import httpx
from httpx import AsyncClient
from sqlalchemy import func, select

from app.db.session import SessionFactory
from app.models import Product
from tests.helpers import STORE_TOKEN, admin, bearer, integration_body, make_tenant
from tests.helpers_catalog import SHOP_MAPPING, authed, by_path, shop_item, shop_payload

PREVIEW = "/api/v1/integrations/preview"


def body(**overrides: Any) -> dict[str, Any]:
    base = {
        "products_url": "https://store.test/products",
        "auth_token": STORE_TOKEN,
        "mapping": SHOP_MAPPING,
    }
    return {**base, **overrides}


async def product_count() -> int:
    async with SessionFactory() as session:
        return await session.scalar(select(func.count()).select_from(Product)) or 0


async def test_preview_shows_parsed_products_coverage_and_never_writes(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed(shop_payload()))

    response = await client.post(PREVIEW, json=body(), headers=bearer(issued))

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["http_status"] == 200 and data["content_type"] == "application/json"
    assert data["detected_items_count"] == 2 and len(data["parsed"]) == 2
    assert data["parsed"][0]["price"] == "2500.00" and data["parsed"][0]["variants"][0]["options"]["size"] == "M"
    assert "raw" not in data["parsed"][0]
    assert data["coverage"]["id"] == {"present": 2, "total": 2}
    assert data["coverage"]["variants"] == {"present": 1, "total": 2}
    assert data["coverage"]["compare_at_price"] == {"present": 1, "total": 2}
    assert data["warnings"] == []
    assert len(data["sample_raw"]) == 2 and data["sample_raw"][0]["name"] == "Linen Shirt"
    assert await product_count() == 0


async def test_preview_masks_secret_looking_keys_and_truncates_long_text(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    item = {"id": 1, "name": "Mug", "price": 10, "api_token": "sk-live-123", "nested": {"Authorization": "Bearer x"}, "blurb": "z" * 2000}
    store(authed([item, {"id": 2, "name": "Cap", "price": 5}, {"id": 3, "name": "Third", "price": 5}]))

    response = await client.post(PREVIEW, json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN}, headers=bearer(issued))

    sample = response.json()["sample_raw"]
    assert len(sample) == 2 and sample[0]["api_token"] == "[hidden]" and sample[0]["nested"]["Authorization"] == "[hidden]"
    assert len(sample[0]["blurb"]) < 400
    assert "sk-live-123" not in response.text


async def test_preview_warns_when_prices_look_like_cents(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed([{"id": i, "name": f"P{i}", "price": 150000 + i * 100} for i in range(3)]))

    plain = await client.post(PREVIEW, json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN}, headers=bearer(issued))
    fixed = await client.post(
        PREVIEW,
        json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN, "mapping": {"price_divisor": 100}},
        headers=bearer(issued),
    )

    assert any("price_divisor" in w for w in plain.json()["warnings"])
    assert fixed.json()["warnings"] == [] and fixed.json()["parsed"][0]["price"] == "1500.00"


async def test_preview_flags_missing_prices_invalid_items_and_duplicates(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed([{"id": 1, "name": "A", "price": "abc"}, {"id": 2, "name": "B", "price": 5}, {"id": 2, "name": "B2", "price": 6}, {"name": "No id", "price": 1}]))

    response = await client.post(PREVIEW, json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN}, headers=bearer(issued))

    text = " ".join(response.json()["warnings"])
    assert "price is missing or not a number in 1 of 4" in text
    assert "2 of 4 items were skipped" in text and "1 items repeat an id" in text
    assert response.json()["coverage"]["id"] == {"present": 1, "total": 4}


async def test_preview_suggests_list_paths_when_items_path_is_wrong(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed({"meta": {"total": 2}, "result": {"products": [{"id": 1, "name": "A", "price": 1}, {"id": 2, "name": "B", "price": 2}]}}))

    response = await client.post(PREVIEW, json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN}, headers=bearer(issued))

    data = response.json()
    assert data["detected_items_count"] == 0 and data["parsed"] == []
    assert "No product list found at items_path ''" in data["warnings"][0]
    assert "'result.products' (2 items)" in data["warnings"][0]


async def test_preview_reports_an_empty_list_and_store_errors(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed({"items": []}))
    empty = await client.post(PREVIEW, json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN, "mapping": {"items_path": "items"}}, headers=bearer(issued))
    store(lambda request: httpx.Response(401))
    denied = await client.post(PREVIEW, json={"products_url": "https://store.test/products"}, headers=bearer(issued))
    store(authed(lambda request: httpx.Response(200, text="<html>nope</html>", headers={"content-type": "text/html"})))
    not_json = await client.post(PREVIEW, json={"products_url": "https://store.test/products", "auth_token": STORE_TOKEN}, headers=bearer(issued))

    assert empty.json()["warnings"] == ["The product list is empty."]
    assert denied.status_code == 502 and denied.json()["detail"] == "Store returned HTTP 401"
    assert not_json.status_code == 502 and "not valid JSON" in not_json.json()["detail"]


async def test_preview_rejects_unsafe_urls(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    for url in ("http://127.0.0.1/products", "http://169.254.169.254/latest", "ftp://store.test/x"):
        response = await client.post(PREVIEW, json={"products_url": url}, headers=bearer(issued))
        assert response.status_code == 422, url
    categories = await client.post(PREVIEW, json={"products_url": "https://93.184.216.34/p", "categories_url": "http://10.0.0.1/c"}, headers=bearer(issued))
    assert categories.status_code == 422


async def test_preview_can_use_the_saved_token_but_only_the_tenants_own(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    store(authed(shop_payload()))
    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(acme))
    request = {"products_url": "https://store.test/products", "use_saved_token": True, "mapping": SHOP_MAPPING}

    own = await client.post(PREVIEW, json=request, headers=bearer(acme))
    foreign = await client.post(PREVIEW, json=request, headers=bearer(other))

    assert own.status_code == 200 and own.json()["detected_items_count"] == 2
    assert foreign.status_code == 409  # the other tenant has no saved token to borrow


async def test_preview_reads_only_the_first_page_and_applies_paging_params(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"items": [shop_item(1, "A", 100), shop_item(2, "B", 200)], "next": "/p?page=2"})

    store(authed(handler))
    config = {"products_url": "https://store.test/products", "auth_token": STORE_TOKEN, "mapping": {"items_path": "items", "price": "price_cents"},
              "pagination": {"type": "page", "page_size": 2, "size_param": "per_page"}}

    response = await client.post(PREVIEW, json=config, headers=bearer(issued))

    assert response.status_code == 200 and seen == ["https://store.test/products?per_page=2&page=1"]


async def test_preview_includes_the_categories_feed(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(by_path({"/products": shop_payload(), "/categories": {"categories": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]}}))
    mapping = {**SHOP_MAPPING, "category_feed": {"items_path": "categories"}}

    response = await client.post(PREVIEW, json=body(mapping=mapping, categories_url="https://store.test/categories"), headers=bearer(issued))

    assert response.json()["categories_count"] == 2


async def test_preview_validates_the_mapping_and_pagination(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    bad_mapping = await client.post(PREVIEW, json=body(mapping={"price_divisor": -1}), headers=bearer(issued))
    bad_paging = await client.post(PREVIEW, json=body(pagination={"type": "cursor"}), headers=bearer(issued))

    assert bad_mapping.status_code == 422 and bad_paging.status_code == 422


async def test_preview_requires_auth_and_admin_variant_checks_the_tenant(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed(shop_payload()))

    anonymous = await client.post(PREVIEW, json=body())
    as_admin = await client.post(f"/api/v1/admin/tenants/{issued.tenant.id}/integration/preview", json=body(), headers=admin())
    unknown = await client.post("/api/v1/admin/tenants/00000000-0000-0000-0000-000000000000/integration/preview", json=body(), headers=admin())

    assert anonymous.status_code == 401
    assert as_admin.status_code == 200 and as_admin.json()["detected_items_count"] == 2
    assert unknown.status_code == 404
    assert json.dumps(as_admin.json()).count(STORE_TOKEN) == 0
