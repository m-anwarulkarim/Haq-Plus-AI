from httpx import AsyncClient

from tests.helpers import ADMIN_SECRET, admin, bearer, make_tenant


async def test_secured_mode_requires_the_admin_secret(client: AsyncClient) -> None:
    missing = await client.get("/api/v1/admin/overview")
    wrong = await client.get("/api/v1/admin/overview", headers={"Authorization": "Bearer nope"})
    ok = await client.get("/api/v1/admin/overview", headers=admin())

    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert ok.status_code == 200


async def test_a_tenant_secret_key_never_grants_admin_access(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.get("/api/v1/admin/tenants", headers=bearer(issued))

    assert response.status_code == 401


async def test_unconfigured_admin_secret_returns_503(client: AsyncClient) -> None:
    from app.core.config import get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={"admin_secret": None}
    )
    try:
        response = await client.get("/api/v1/admin/overview", headers=admin())
    finally:
        app.dependency_overrides.pop(get_settings, None)

    assert response.status_code == 503
    assert response.json()["detail"] == "Admin access is not configured"


async def test_open_mode_allows_admin_without_credentials(client: AsyncClient, open_access: None) -> None:
    response = await client.get("/api/v1/admin/tenants")

    assert response.status_code == 200


async def test_access_endpoint_reports_the_mode_without_auth(client: AsyncClient) -> None:
    secured = await client.get("/api/v1/access")

    assert secured.json() == {"open_access": False}


async def test_access_endpoint_reports_open_mode(client: AsyncClient, open_access: None) -> None:
    assert (await client.get("/api/v1/access")).json() == {"open_access": True}


async def test_open_tenant_list_is_hidden_when_secured(client: AsyncClient) -> None:
    await make_tenant("acme")

    response = await client.get("/api/v1/open/tenants")

    assert response.status_code == 404


async def test_open_tenant_list_in_open_mode(client: AsyncClient, open_access: None) -> None:
    issued = await make_tenant("acme")

    response = await client.get("/api/v1/open/tenants")

    assert response.json() == [
        {"id": str(issued.tenant.id), "name": "Acme", "slug": "acme", "is_active": True}
    ]


async def test_open_tenant_header_opens_the_tenant_dashboard_in_open_mode(
    client: AsyncClient, open_access: None
) -> None:
    issued = await make_tenant("acme")

    response = await client.get("/api/v1/me", headers={"X-Open-Tenant": str(issued.tenant.id)})

    assert response.status_code == 200
    assert response.json()["slug"] == "acme"


async def test_open_tenant_header_is_ignored_when_secured(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.get("/api/v1/me", headers={"X-Open-Tenant": str(issued.tenant.id)})

    assert response.status_code == 401


async def test_open_tenant_header_is_ignored_when_an_authorization_header_is_sent(
    client: AsyncClient, open_access: None
) -> None:
    issued = await make_tenant("acme")

    response = await client.get(
        "/api/v1/me",
        headers={"X-Open-Tenant": str(issued.tenant.id), "Authorization": "Bearer sk_wrong"},
    )

    assert response.status_code == 401


async def test_open_tenant_header_rejects_unknown_and_malformed_ids(
    client: AsyncClient, open_access: None
) -> None:
    unknown = await client.get(
        "/api/v1/me", headers={"X-Open-Tenant": "00000000-0000-0000-0000-000000000000"}
    )
    malformed = await client.get("/api/v1/me", headers={"X-Open-Tenant": "not-a-uuid"})

    assert unknown.status_code == 401
    assert malformed.status_code == 401


async def test_open_tenant_header_cannot_open_a_suspended_tenant(
    client: AsyncClient, open_access: None
) -> None:
    issued = await make_tenant("acme")
    await client.patch(
        f"/api/v1/admin/tenants/{issued.tenant.id}", json={"is_active": False}
    )

    response = await client.get("/api/v1/me", headers={"X-Open-Tenant": str(issued.tenant.id)})

    assert response.status_code == 403


async def test_admin_secret_is_not_accepted_as_a_tenant_key(client: AsyncClient) -> None:
    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {ADMIN_SECRET}"})

    assert response.status_code == 401
