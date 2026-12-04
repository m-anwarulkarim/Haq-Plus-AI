import json
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionFactory
from app.models import AuditLog
from tests.helpers import admin, bearer, integration_body, make_tenant
from tests.helpers_catalog import SHOP_MAPPING, shop_item

URL = "/api/v1/products/import"
CSV = b"id,name,price,stock\n1,Mug,120.50,4\n2,Cap,80,0\n"
FLAT = {"id": "id", "name": "name", "price": "price", "stock": "stock"}


def upload(content: bytes, name: str = "products.csv", **form: Any) -> dict[str, Any]:
    return {
        "files": {"file": (name, content, "application/octet-stream")},
        "data": {k: (json.dumps(v) if isinstance(v, dict) else str(v)) for k, v in form.items()},
    }


async def products(client: AsyncClient, issued: Any) -> dict[str, Any]:
    listed = await client.get("/api/v1/products", headers=bearer(issued))
    return {p["external_id"]: p for p in listed.json()}


async def test_csv_import_creates_products_using_an_explicit_mapping(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.post(URL, headers=bearer(issued), **upload(CSV, mapping=FLAT))

    assert response.status_code == 200, response.text
    assert response.json()["created"] == 2 and response.json()["complete"] is True
    listed = await products(client, issued)
    assert listed["1"]["price"] == "120.50" and listed["1"]["stock_quantity"] == 4
    assert listed["2"]["in_stock"] is False


async def test_import_uses_the_saved_mapping_and_format_when_none_is_given(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await client.put("/api/v1/integrations", json=integration_body(products_mapping=SHOP_MAPPING), headers=bearer(issued))
    payload = {"data": {"items": [shop_item(1, "Linen Shirt", 250000)]}}

    response = await client.post(URL, headers=bearer(issued), **upload(json.dumps(payload).encode(), "feed.json"))

    assert response.status_code == 200 and response.json()["created"] == 1
    assert (await products(client, issued))["1"]["price"] == "2500.00"


async def test_import_reads_xml_and_json_and_honours_the_format_field(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    xml = b"<items><item><id>1</id><name>Mug</name><price>10</price></item><item><id>2</id><name>Cap</name><price>5</price></item></items>"
    as_json = json.dumps([{"id": "3", "name": "Bag", "price": 7}]).encode()

    from_xml = await client.post(URL, headers=bearer(issued), **upload(xml, "f.xml", mapping={"items_path": "items.item"}))
    from_json = await client.post(URL, headers=bearer(issued), **upload(as_json, "data.txt", format="json"))

    assert from_xml.json()["created"] == 2 and from_json.json()["created"] == 1


async def test_import_never_deactivates_unless_replace_is_set(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.post(URL, headers=bearer(issued), **upload(CSV, mapping=FLAT))
    one_row = b"id,name,price\n1,Mug,99\n"

    kept = await client.post(URL, headers=bearer(issued), **upload(one_row, mapping=FLAT))
    replaced = await client.post(URL, headers=bearer(issued), **upload(one_row, mapping=FLAT, replace="true"))
    listed = await products(client, issued)

    assert kept.json()["deactivated"] == 0 and kept.json()["updated"] == 1
    assert replaced.json()["deactivated"] == 1
    assert listed["1"]["is_active"] is True and listed["2"]["is_active"] is False and listed["1"]["price"] == "99.00"


async def test_import_records_a_run_with_the_import_trigger(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    await client.post(URL, headers=bearer(issued), **upload(CSV, mapping=FLAT))
    runs = (await client.get("/api/v1/integrations/sync-runs", headers=bearer(issued))).json()

    assert [(r["trigger"], r["status"]) for r in runs] == [("import", "success")]


@pytest.mark.parametrize(
    ("content", "form", "message"),
    [
        (b"", {}, "empty"),
        (b"not json at all", {"format": "json"}, "valid JSON"),
        (b"id,name,price\n1,,x\n", {"mapping": FLAT}, "field mapping"),
        (b'{"nothing": []}', {"format": "json"}, "No product list"),
        (CSV, {"mapping": {"price_divisor": -1}}, "Invalid mapping"),
        (CSV, {"mapping": "not json"}, "Invalid mapping"),
        (CSV, {"format": "yaml"}, "format must be"),
    ],
)
async def test_bad_uploads_are_rejected_with_a_message(client: AsyncClient, content: bytes, form: dict[str, Any], message: str) -> None:
    issued = await make_tenant("acme")
    form = {k: (v if isinstance(v, dict | str) else str(v)) for k, v in form.items()}

    response = await client.post(URL, headers=bearer(issued), files={"file": ("p.csv", content)}, data={k: json.dumps(v) if isinstance(v, dict) else v for k, v in form.items()})

    assert response.status_code == 422 and message in response.json()["detail"]


async def test_oversized_uploads_are_rejected(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    issued = await make_tenant("acme")
    monkeypatch.setattr("app.api.v1.import_support.get_settings", lambda: get_settings().model_copy(update={"max_import_bytes": 50}))

    response = await client.post(URL, headers=bearer(issued), **upload(CSV * 10, mapping=FLAT))

    assert response.status_code == 413


async def test_import_ignores_manual_ids_and_is_tenant_scoped(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    manual = b"id,name,price\nmanual-1,Hijack,1\n7,Real,5\n"

    result = await client.post(URL, headers=bearer(acme), **upload(manual, mapping=FLAT))

    assert result.json()["created"] == 1 and result.json()["skipped"] == 1
    assert await products(client, other) == {}


async def test_import_requires_authentication(client: AsyncClient) -> None:
    response = await client.post(URL, **upload(CSV))

    assert response.status_code == 401


async def test_admin_import_is_audited_without_file_contents(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    url = f"/api/v1/admin/tenants/{issued.tenant.id}/products/import"

    response = await client.post(url, headers=admin(), **upload(CSV, mapping=FLAT, replace="false"))
    missing = await client.post(
        "/api/v1/admin/tenants/00000000-0000-0000-0000-000000000000/products/import", headers=admin(), **upload(CSV)
    )

    assert response.status_code == 200 and response.json()["created"] == 2 and missing.status_code == 404
    async with SessionFactory() as session:
        entry = await session.scalar(select(AuditLog).where(AuditLog.action == "product.import"))
    assert entry is not None and entry.tenant_id == issued.tenant.id
    assert entry.details["created"] == 2 and entry.details["file"] == "products.csv"
    assert "Mug" not in json.dumps(entry.details)
