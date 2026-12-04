import json
import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import SessionFactory
from app.models import AuditLog, Tenant
from tests.fake_llm import ScriptedChat, say
from tests.helpers import admin, bearer, make_order, make_tenant, storefront

BASE = "/api/v1/admin/tenants"
VALID = {"name": "Green Shop", "slug": "green-shop", "contact_email": "owner@green.test", "notes": "vip"}


async def audit_actions(tenant_id: Any = None) -> list[str]:
    async with SessionFactory() as session:
        stmt = select(AuditLog.action).order_by(AuditLog.created_at, AuditLog.id)
        if tenant_id:
            stmt = stmt.where(AuditLog.tenant_id == tenant_id)
        return list(await session.scalars(stmt))


async def test_create_tenant_returns_keys_once_and_they_work(client: AsyncClient) -> None:
    response = await client.post(BASE, json=VALID, headers=admin())

    assert response.status_code == 201
    body = response.json()
    assert body["tenant"]["slug"] == "green-shop" and body["tenant"]["is_active"] is True
    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {body['secret_key']}"})
    assert me.status_code == 200 and me.json()["public_key"] == body["public_key"]
    detail = await client.get(f"{BASE}/{body['tenant']['id']}", headers=admin())
    assert body["secret_key"] not in detail.text


async def test_create_rejects_duplicate_and_malformed_slugs(client: AsyncClient) -> None:
    await client.post(BASE, json=VALID, headers=admin())

    duplicate = await client.post(BASE, json=VALID, headers=admin())
    bad_slug = await client.post(BASE, json={**VALID, "slug": "Bad Slug"}, headers=admin())
    bad_email = await client.post(BASE, json={**VALID, "slug": "ok-slug", "contact_email": "x"}, headers=admin())

    assert duplicate.status_code == 409
    assert bad_slug.status_code == 422
    assert bad_email.status_code == 422


async def test_list_filters_searches_sorts_and_paginates(client: AsyncClient) -> None:
    for slug in ("alpha", "bravo", "charlie"):
        await make_tenant(slug)
    bravo = (await client.get(BASE, params={"search": "bravo"}, headers=admin())).json()
    await client.patch(f"{BASE}/{bravo['items'][0]['id']}", json={"is_active": False}, headers=admin())

    page = await client.get(BASE, params={"sort": "name_asc", "page_size": 2}, headers=admin())
    suspended = await client.get(BASE, params={"status": "suspended"}, headers=admin())
    active = await client.get(BASE, params={"status": "active", "sort": "name_asc"}, headers=admin())

    assert [t["slug"] for t in page.json()["items"]] == ["alpha", "bravo"]
    assert page.json()["total"] == 3 and page.json()["page_size"] == 2
    assert [t["slug"] for t in suspended.json()["items"]] == ["bravo"]
    assert [t["slug"] for t in active.json()["items"]] == ["alpha", "charlie"]


async def test_list_search_escapes_like_wildcards(client: AsyncClient) -> None:
    await make_tenant("alpha")

    response = await client.get(BASE, params={"search": "%"}, headers=admin())

    assert response.json()["total"] == 0


async def test_list_rejects_bad_pagination(client: AsyncClient) -> None:
    assert (await client.get(BASE, params={"page": 0}, headers=admin())).status_code == 422
    assert (await client.get(BASE, params={"page_size": 101}, headers=admin())).status_code == 422


async def test_list_sales_sort_and_counts(client: AsyncClient) -> None:
    small = await make_tenant("small")
    big = await make_tenant("big")
    await make_order(small.tenant.id, total="10.00")
    await make_order(big.tenant.id, total="500.00")
    await make_order(big.tenant.id, total="20.00", status="failed")

    response = await client.get(BASE, params={"sort": "sales_desc"}, headers=admin())

    items = response.json()["items"]
    assert [t["slug"] for t in items] == ["big", "small"]
    assert items[0]["orders_count"] == 2 and items[0]["last_order_at"] is not None
    assert items[0]["integration_configured"] is False and items[0]["products_count"] == 0


async def test_detail_includes_sales_breakdown_and_keys(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await make_order(issued.tenant.id, total="100.00")
    await make_order(issued.tenant.id, total="50.50")
    await make_order(issued.tenant.id, status="failed", total="1.00")

    detail = (await client.get(f"{BASE}/{issued.tenant.id}", headers=admin())).json()

    assert detail["sales_30d"] == [{"currency": "BDT", "amount": "150.50"}]
    assert detail["confirmed_orders_30d"] == 2
    assert detail["order_status_breakdown"] == {"pending": 0, "confirmed": 2, "failed": 1, "cancelled": 0}
    assert detail["keys"]["total"] == 1 and detail["keys"]["active"] == 1
    assert detail["integration"] is None and detail["chat_enabled"] is True


async def test_unknown_tenant_is_404(client: AsyncClient) -> None:
    response = await client.get(f"{BASE}/{uuid.uuid4()}", headers=admin())

    assert response.status_code == 404 and response.json()["detail"] == "Tenant not found"


async def test_patch_updates_fields_and_audits_old_and_new(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.patch(
        f"{BASE}/{issued.tenant.id}",
        json={"name": "Acme Ltd", "notes": "n", "chat_enabled": False, "assistant_instructions": "Be kind"},
        headers=admin(),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Acme Ltd" and body["chat_enabled"] is False
    async with SessionFactory() as session:
        entry = await session.scalar(select(AuditLog).where(AuditLog.action == "tenant.update"))
    assert entry is not None
    assert entry.details["name"] == {"old": "Acme", "new": "Acme Ltd"}
    assert "is_active" not in entry.details


async def test_patch_rejects_null_for_required_fields_and_long_instructions(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    url = f"{BASE}/{issued.tenant.id}"

    assert (await client.patch(url, json={"name": None}, headers=admin())).status_code == 422
    assert (await client.patch(url, json={"assistant_instructions": "x" * 2001}, headers=admin())).status_code == 422
    assert (await client.patch(url, json={"slug": "NOPE"}, headers=admin())).status_code == 422


async def test_patch_slug_conflict_and_noop(client: AsyncClient) -> None:
    first = await make_tenant("first")
    await make_tenant("second")

    conflict = await client.patch(f"{BASE}/{first.tenant.id}", json={"slug": "second"}, headers=admin())
    same = await client.patch(f"{BASE}/{first.tenant.id}", json={"slug": "first"}, headers=admin())

    assert conflict.status_code == 409 and same.status_code == 200
    assert await audit_actions(first.tenant.id) == []


async def test_suspend_and_reactivate_use_dedicated_actions(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    url = f"{BASE}/{issued.tenant.id}"

    await client.patch(url, json={"is_active": False}, headers=admin())
    await client.patch(url, json={"is_active": True}, headers=admin())

    assert await audit_actions(issued.tenant.id) == ["tenant.suspend", "tenant.activate"]


async def test_suspended_tenant_is_rejected_on_storefront_and_dashboard(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.patch(f"{BASE}/{issued.tenant.id}", json={"is_active": False}, headers=admin())

    storefront_call = await client.post(
        "/api/v1/chat", json={"message": "hi", "customer_ref": "cust-0001-abcdefgh"}, headers=storefront(issued)
    )
    dashboard_call = await client.get("/api/v1/products", headers=bearer(issued))
    admin_still_works = await client.get(f"{BASE}/{issued.tenant.id}", headers=admin())

    assert storefront_call.status_code == 403
    assert storefront_call.json()["detail"] == "This account is suspended"
    assert dashboard_call.status_code == 403
    assert admin_still_works.status_code == 200

    await client.patch(f"{BASE}/{issued.tenant.id}", json={"is_active": True}, headers=admin())
    assert (await client.get("/api/v1/products", headers=bearer(issued))).status_code == 200


async def test_delete_requires_matching_slug_and_removes_everything(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    await make_order(issued.tenant.id)
    url = f"{BASE}/{issued.tenant.id}"

    wrong = await client.delete(url, params={"confirm_slug": "nope"}, headers=admin())
    missing = await client.delete(url, headers=admin())
    done = await client.delete(url, params={"confirm_slug": "acme"}, headers=admin())

    assert wrong.status_code == 422 and missing.status_code == 422
    assert done.status_code == 204
    assert (await client.get(url, headers=admin())).status_code == 404
    assert "tenant.delete" in await audit_actions(issued.tenant.id)  # audit outlives the tenant
    async with SessionFactory() as session:
        assert await session.scalar(select(Tenant).where(Tenant.id == issued.tenant.id)) is None


async def test_delete_purges_langgraph_threads_and_memories(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    other = await make_tenant("other")
    runtime._llm = ScriptedChat(script=[say("Hi!"), say("Hi!")])
    mine = (await client.post("/api/v1/chat", json={"message": "hello", "customer_ref": "cust-0001-abcdefgh"}, headers=storefront(issued))).json()
    theirs = (await client.post("/api/v1/chat", json={"message": "hello", "customer_ref": "cust-0001-abcdefgh"}, headers=storefront(other))).json()
    await runtime.store.aput(("memories", str(issued.tenant.id), "cust"), "k1", {"content": "likes red"})
    await runtime.store.aput(("memories", str(other.tenant.id), "cust"), "k1", {"content": "likes blue"})

    await client.delete(f"{BASE}/{issued.tenant.id}", params={"confirm_slug": "acme"}, headers=admin())

    def config(tenant: Any, conversation: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": f"{tenant.tenant.id}:{conversation}"}}

    assert await runtime.checkpointer.aget_tuple(config(issued, mine["conversation_id"])) is None
    assert await runtime.checkpointer.aget_tuple(config(other, theirs["conversation_id"])) is not None
    assert await runtime.store.asearch(("memories", str(issued.tenant.id))) == []
    assert len(await runtime.store.asearch(("memories", str(other.tenant.id)))) == 1


async def test_chat_is_blocked_when_disabled(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    await client.patch(f"{BASE}/{issued.tenant.id}", json={"chat_enabled": False}, headers=admin())

    chat = await client.post(
        "/api/v1/chat", json={"message": "hi", "customer_ref": "cust-0001-abcdefgh"}, headers=storefront(issued)
    )
    image = await client.post(
        "/api/v1/chat/image",
        files={"image": ("a.png", b"x", "image/png")},
        data={"customer_ref": "cust-0001-abcdefgh"},
        headers=storefront(issued),
    )

    assert chat.status_code == 403 and chat.json() == {"detail": "Chat is disabled for this account"}
    assert image.status_code == 403


async def test_image_chat_is_blocked_when_image_search_is_disabled(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    await client.patch(f"{BASE}/{issued.tenant.id}", json={"image_search_enabled": False}, headers=admin())

    image = await client.post(
        "/api/v1/chat/image",
        files={"image": ("a.png", b"x", "image/png")},
        data={"customer_ref": "cust-0001-abcdefgh"},
        headers=storefront(issued),
    )

    assert image.status_code == 403
    assert image.json()["detail"] == "Image search is disabled for this account"
    assert json.loads(image.text)  # still a JSON error body
