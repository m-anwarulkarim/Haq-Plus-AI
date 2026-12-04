from datetime import UTC, datetime, timedelta

from httpx import AsyncClient

from tests.helpers import admin, make_order, make_tenant

ADMIN = "/api/v1/admin"


async def test_overview_on_an_empty_platform(client: AsyncClient) -> None:
    body = (await client.get(f"{ADMIN}/overview", headers=admin())).json()

    assert body["tenants_total"] == 0 and body["today_sales_by_currency"] == []
    assert len(body["daily"]) == 14 and body["chart_currency"] == "BDT"
    assert body["top_tenants"] == [] and body["recent_problems"] == [] and body["recent_audit"] == []


async def test_overview_aggregates_across_tenants_and_currencies(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    await make_order(acme.tenant.id, total="100.00")
    await make_order(acme.tenant.id, total="50.00")
    await make_order(other.tenant.id, total="7.00", currency="USD")
    await make_order(other.tenant.id, status="pending")
    await make_order(other.tenant.id, status="failed", failure_reason="Store down")
    await make_order(acme.tenant.id, total="900.00", created_at=datetime.now(UTC) - timedelta(days=3))
    await client.patch(f"{ADMIN}/tenants/{other.tenant.id}", json={"is_active": False}, headers=admin())

    body = (await client.get(f"{ADMIN}/overview", headers=admin())).json()

    assert (body["tenants_total"], body["tenants_active"], body["tenants_suspended"]) == (2, 1, 1)
    assert body["today_orders"] == 3
    assert body["today_sales_by_currency"] == [
        {"currency": "BDT", "amount": "150.00"},
        {"currency": "USD", "amount": "7.00"},
    ]
    assert body["pending_orders"] == 1 and body["failed_orders_total"] == 1
    assert body["chart_currency"] == "BDT"
    assert body["daily"][-1]["sales"] == "150.00" and body["daily"][-1]["orders"] == 3
    assert body["daily"][-4]["sales"] == "900.00"
    assert body["top_tenants"][0] == {
        "id": str(acme.tenant.id), "name": "Acme", "orders": 3, "sales": "1050.00", "currency": "BDT",
    }
    assert body["recent_problems"][0]["tenant_name"] == "Other"
    assert body["recent_problems"][0]["reason"] == "Store down"
    assert body["recent_audit"][0]["action"] == "tenant.suspend"


async def test_audit_log_filters_pages_and_orders_newest_first(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    for name in ("One", "Two"):
        await client.patch(f"{ADMIN}/tenants/{acme.tenant.id}", json={"name": name}, headers=admin())
    await client.patch(f"{ADMIN}/tenants/{other.tenant.id}", json={"is_active": False}, headers=admin())

    everything = (await client.get(f"{ADMIN}/audit", headers=admin())).json()
    mine = (await client.get(f"{ADMIN}/audit", params={"tenant_id": str(acme.tenant.id)}, headers=admin())).json()
    suspends = (await client.get(f"{ADMIN}/audit", params={"action": "tenant.suspend"}, headers=admin())).json()
    typed = (await client.get(f"{ADMIN}/audit", params={"entity_type": "nothing"}, headers=admin())).json()
    page_two = (await client.get(f"{ADMIN}/audit", params={"page": 2, "page_size": 2}, headers=admin())).json()

    assert everything["total"] == 3 and everything["items"][0]["action"] == "tenant.suspend"
    assert [e["details"]["name"]["new"] for e in mine["items"]] == ["Two", "One"]
    assert mine["items"][0]["tenant_name"] == "Two" and mine["items"][0]["actor"] == "admin"
    assert suspends["total"] == 1 and typed["total"] == 0
    assert len(page_two["items"]) == 1


async def test_audit_redacts_secret_looking_keys() -> None:
    from app.services.admin.audit import _jsonable

    cleaned = _jsonable({"auth_token": "abc", "nested": {"secret_key": "x", "name": "ok"}, "price": 1})

    assert cleaned == {"auth_token": "[redacted]", "nested": {"secret_key": "[redacted]", "name": "ok"}, "price": 1}


async def test_system_info_is_read_only_and_hides_the_llm_key(client: AsyncClient) -> None:
    response = await client.get(f"{ADMIN}/system", headers=admin())

    body = response.json()
    assert response.status_code == 200 and body["db_ok"] is True
    assert body["environment"] == "test" and body["open_access"] is False
    assert body["llm_configured"] is False
    assert "api_key" not in response.text.lower()
    assert (await client.post(f"{ADMIN}/system", headers=admin())).status_code == 405
