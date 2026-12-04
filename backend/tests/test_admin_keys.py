import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import SessionFactory
from app.models import AuditLog
from tests.helpers import admin, bearer, make_tenant


def keys_url(issued: Any) -> str:
    return f"/api/v1/admin/tenants/{issued.tenant.id}/keys"


async def test_list_never_exposes_secrets_or_hashes(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.get(keys_url(issued), headers=admin())

    assert response.status_code == 200
    key = response.json()[0]
    assert key["public_key"] == issued.public_key and key["is_active"] is True
    assert set(key) == {"id", "tenant_id", "public_key", "label", "is_active", "created_at", "last_used_at"}
    assert issued.secret_key not in response.text


async def test_create_key_returns_a_working_secret_once(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    created = await client.post(keys_url(issued), json={"label": "ci"}, headers=admin())

    assert created.status_code == 201
    body = created.json()
    assert body["key"]["label"] == "ci"
    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {body['secret_key']}"})
    assert me.status_code == 200
    listed = await client.get(keys_url(issued), headers=admin())
    assert body["secret_key"] not in listed.text and len(listed.json()) == 2


async def test_rotate_invalidates_the_old_secret_and_keeps_the_public_key(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    key_id = (await client.get(keys_url(issued), headers=admin())).json()[0]["id"]

    rotated = await client.post(f"/api/v1/admin/keys/{key_id}/rotate", headers=admin())

    body = rotated.json()
    assert rotated.status_code == 200 and body["key"]["public_key"] == issued.public_key
    assert body["secret_key"] != issued.secret_key
    assert (await client.get("/api/v1/me", headers=bearer(issued))).status_code == 401
    new_headers = {"Authorization": f"Bearer {body['secret_key']}"}
    assert (await client.get("/api/v1/me", headers=new_headers)).status_code == 200


async def test_revoke_and_reactivate_a_key(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    key_id = (await client.get(keys_url(issued), headers=admin())).json()[0]["id"]

    revoked = await client.patch(f"/api/v1/admin/keys/{key_id}", json={"is_active": False}, headers=admin())
    blocked = await client.get("/api/v1/me", headers=bearer(issued))
    await client.patch(f"/api/v1/admin/keys/{key_id}", json={"is_active": True}, headers=admin())
    restored = await client.get("/api/v1/me", headers=bearer(issued))

    assert revoked.json()["is_active"] is False
    assert blocked.status_code == 401 and restored.status_code == 200


async def test_rename_and_validation(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    key_id = (await client.get(keys_url(issued), headers=admin())).json()[0]["id"]

    renamed = await client.patch(f"/api/v1/admin/keys/{key_id}", json={"label": "web"}, headers=admin())
    empty = await client.patch(f"/api/v1/admin/keys/{key_id}", json={"label": ""}, headers=admin())
    null = await client.patch(f"/api/v1/admin/keys/{key_id}", json={"is_active": None}, headers=admin())

    assert renamed.json()["label"] == "web"
    assert empty.status_code == 422 and null.status_code == 422


async def test_delete_key_and_404s(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    key_id = (await client.get(keys_url(issued), headers=admin())).json()[0]["id"]

    deleted = await client.delete(f"/api/v1/admin/keys/{key_id}", headers=admin())
    again = await client.delete(f"/api/v1/admin/keys/{key_id}", headers=admin())
    rotate_missing = await client.post(f"/api/v1/admin/keys/{uuid.uuid4()}/rotate", headers=admin())
    missing_tenant = await client.get(f"/api/v1/admin/tenants/{uuid.uuid4()}/keys", headers=admin())

    assert deleted.status_code == 204
    assert again.status_code == 404 and rotate_missing.status_code == 404 and missing_tenant.status_code == 404


async def test_key_audit_rows_contain_no_secrets(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    created = (await client.post(keys_url(issued), json={"label": "ci"}, headers=admin())).json()
    key_id = created["key"]["id"]
    rotated = (await client.post(f"/api/v1/admin/keys/{key_id}/rotate", headers=admin())).json()
    await client.patch(f"/api/v1/admin/keys/{key_id}", json={"is_active": False}, headers=admin())

    async with SessionFactory() as session:
        entries = list(await session.scalars(select(AuditLog).order_by(AuditLog.created_at)))

    assert [e.action for e in entries] == ["key.create", "key.rotate", "key.revoke"]
    blob = " ".join(f"{e.summary} {e.details}" for e in entries)
    for secret in (created["secret_key"], rotated["secret_key"]):
        assert secret not in blob
