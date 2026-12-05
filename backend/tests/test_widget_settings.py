from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import SessionFactory
from app.models import AuditLog, Tenant, WidgetSettings
from app.services import widget_contrast
from app.services.widget_settings import DEFAULT_GREETING_BN, DEFAULT_GREETING_EN
from tests.helpers import admin, bearer, make_tenant, storefront

CONFIG = "/api/v1/widget/config"
SETTINGS = "/api/v1/widget/settings"
FULL = {
    "primary_color": "#7C3AED",
    "accent_color": "#10B981",
    "title": "  Shop Helper \n",
    "greeting_en": "Welcome!",
    "greeting_bn": "স্বাগতম!",
    "launcher_label": "Chat",
    "position": "left",
    "logo_url": "https://cdn.shop.test/logo.png",
    "default_language": "bn",
    "theme": "gradient",
}


def admin_url(issued: Any) -> str:
    return f"/api/v1/admin/tenants/{issued.tenant.id}/widget"


async def test_public_config_defaults_use_the_tenant_name(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.get(CONFIG, headers=storefront(issued))

    assert response.status_code == 200
    assert response.json() == {
        "title": "Acme assistant",
        "greeting": {"en": DEFAULT_GREETING_EN, "bn": DEFAULT_GREETING_BN},
        "launcher_label": None,
        "position": "right",
        "logo_url": None,
        "default_language": "auto",
        "theme": "solid",
        "colors": {"primary": "#1d4ed8", "accent": "#f59e0b"},
        "chat_enabled": True,
        "image_search_enabled": True,
    }


async def test_public_config_is_cacheable_and_leaks_nothing_private(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.put(SETTINGS, json=FULL, headers=bearer(issued))

    response = await client.get(CONFIG, headers=storefront(issued))

    assert response.headers["cache-control"] == "public, max-age=60"
    text = response.text
    for private in (str(issued.tenant.id), issued.secret_key, issued.public_key, "updated_at", "warnings"):
        assert private not in text
    assert set(response.json()) == {
        "title", "greeting", "launcher_label", "position", "logo_url",
        "default_language", "theme", "colors", "chat_enabled", "image_search_enabled",
    }  # fmt: skip


async def test_public_config_requires_a_valid_public_key(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    assert (await client.get(CONFIG)).status_code == 401
    assert (await client.get(CONFIG, headers={"X-Public-Key": "pk_nope"})).status_code == 401
    assert (await client.get(CONFIG, headers=bearer(issued))).status_code == 401


async def test_public_config_is_rejected_for_a_suspended_tenant(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.patch(
        f"/api/v1/admin/tenants/{issued.tenant.id}", json={"is_active": False}, headers=admin()
    )

    assert (await client.get(CONFIG, headers=storefront(issued))).status_code == 403


async def test_public_config_reports_disabled_features(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.patch(
        f"/api/v1/admin/tenants/{issued.tenant.id}", json={"image_search_enabled": False}, headers=admin()
    )

    body = (await client.get(CONFIG, headers=storefront(issued))).json()

    assert body["chat_enabled"] is True and body["image_search_enabled"] is False


async def test_public_config_is_rate_limited(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.rate_limit import SlidingWindowLimiter

    issued = await make_tenant("acme")
    limiter = SlidingWindowLimiter(2)
    monkeypatch.setattr("app.api.deps.get_storefront_limiter", lambda: limiter)

    codes = [(await client.get(CONFIG, headers=storefront(issued))).status_code for _ in range(3)]

    assert codes == [200, 200, 429]


async def test_cors_allows_the_public_key_header_on_the_config(client: AsyncClient) -> None:
    from app.core.config import get_settings

    origin = get_settings().cors_origins[0]
    response = await client.options(
        CONFIG,
        headers={"Origin": origin, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "x-public-key"},
    )  # fmt: skip

    assert response.status_code == 200
    assert "x-public-key" in response.headers["access-control-allow-headers"].lower()


async def test_tenant_get_returns_defaults_and_empty_warnings(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    body = (await client.get(SETTINGS, headers=bearer(issued))).json()

    assert body["primary_color"] == "#1d4ed8" and body["title"] is None and body["updated_at"] is None
    assert body["warnings"] == []
    assert body["defaults"] == {
        "title": "Acme assistant", "greeting_en": DEFAULT_GREETING_EN, "greeting_bn": DEFAULT_GREETING_BN,
    }  # fmt: skip


async def test_tenant_put_round_trips_and_normalises(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    saved = await client.put(SETTINGS, json=FULL, headers=bearer(issued))

    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["primary_color"] == "#7c3aed" and body["accent_color"] == "#10b981"
    assert body["title"] == "Shop Helper" and body["position"] == "left" and body["theme"] == "gradient"
    assert (await client.get(SETTINGS, headers=bearer(issued))).json() == body
    public = (await client.get(CONFIG, headers=storefront(issued))).json()
    assert public["title"] == "Shop Helper" and public["greeting"] == {"en": "Welcome!", "bn": "স্বাগতম!"}
    assert public["colors"] == {"primary": "#7c3aed", "accent": "#10b981"}
    assert public["logo_url"] == "https://cdn.shop.test/logo.png" and public["default_language"] == "bn"


async def test_put_is_a_full_replace_and_missing_fields_reset(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.put(SETTINGS, json=FULL, headers=bearer(issued))

    saved = await client.put(SETTINGS, json={"title": "Only title"}, headers=bearer(issued))

    body = saved.json()
    assert body["title"] == "Only title" and body["greeting_en"] is None and body["logo_url"] is None
    assert body["primary_color"] == "#1d4ed8" and body["position"] == "right" and body["theme"] == "solid"


async def test_blank_texts_become_defaults_and_controls_are_removed(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    saved = await client.put(
        SETTINGS,
        json={"title": "   ", "greeting_en": "Hi\x00 there\x07\nfriend", "launcher_label": "", "logo_url": "  "},
        headers=bearer(issued),
    )

    body = saved.json()
    assert body["title"] is None and body["launcher_label"] is None and body["logo_url"] is None
    assert body["greeting_en"] == "Hi there friend"
    public = (await client.get(CONFIG, headers=storefront(issued))).json()
    assert public["title"] == "Acme assistant"


@pytest.mark.parametrize(
    "payload",
    [
        {"primary_color": "red"},
        {"primary_color": "#fff"},
        {"accent_color": "#12345g"},
        {"accent_color": "123456"},
        {"primary_color": "#1234567"},
        {"title": "x" * 61},
        {"greeting_en": "x" * 301},
        {"greeting_bn": "ক" * 301},
        {"launcher_label": "x" * 41},
        {"position": "top"},
        {"default_language": "fr"},
        {"theme": "rainbow"},
        {"logo_url": "http://cdn.shop.test/logo.png"},
        {"logo_url": "javascript:alert(1)"},
        {"logo_url": "data:image/png;base64,AAAA"},
        {"logo_url": "/relative/logo.png"},
        {"logo_url": "//cdn.shop.test/logo.png"},
        {"logo_url": "https://cdn.shop.test/lo go.png"},
        {"logo_url": "https://cdn.shop.test/logo.png\n"},
        {"logo_url": "https://user:pw@cdn.shop.test/logo.png"},
        {"logo_url": "https:///logo.png"},
        {"logo_url": "https://cdn.shop.test/" + "a" * 500},
        {"unknown_field": "x"},
        {"title": 5},
    ],
)
async def test_invalid_settings_are_rejected(client: AsyncClient, payload: dict[str, Any]) -> None:
    issued = await make_tenant("acme")

    response = await client.put(SETTINGS, json=payload, headers=bearer(issued))

    assert response.status_code == 422
    assert (await client.get(SETTINGS, headers=bearer(issued))).json()["updated_at"] is None


async def test_text_at_the_limit_is_accepted(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    saved = await client.put(
        SETTINGS, json={"title": "t" * 60, "greeting_bn": "ক" * 300, "launcher_label": "l" * 40}, headers=bearer(issued)
    )  # fmt: skip

    assert saved.status_code == 200


async def test_contrast_warnings_do_not_block_saving(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    saved = await client.put(
        SETTINGS, json={"primary_color": "#ffff00", "accent_color": "#1d4ed8"}, headers=bearer(issued)
    )

    assert saved.status_code == 200
    warnings = saved.json()["warnings"]
    assert len(warnings) == 1
    assert warnings[0].startswith("Primary colour is too light for white text (contrast 1.1:1, need 4.5:1)")
    assert (await client.get(SETTINGS, headers=bearer(issued))).json()["warnings"] == warnings


async def test_a_chosen_light_accent_is_warned_about(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    saved = await client.put(SETTINGS, json={"accent_color": "#fde047"}, headers=bearer(issued))

    assert [w.split(" colour")[0] for w in saved.json()["warnings"]] == ["Accent"]


def test_contrast_maths_matches_wcag_reference_values() -> None:
    assert widget_contrast.contrast_with_white("#000000") == pytest.approx(21.0)
    assert widget_contrast.contrast_with_white("#ffffff") == pytest.approx(1.0)
    assert widget_contrast.contrast_with_white("#777777") == pytest.approx(4.48, abs=0.01)
    assert widget_contrast.warnings_for("#1d4ed8", None) == []
    assert widget_contrast.warnings_for(None, "#f59e0b") == [
        "Accent colour is too light for white text (contrast 2.1:1, need 4.5:1)"
    ]


async def test_settings_require_the_secret_key(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    assert (await client.get(SETTINGS)).status_code == 401
    assert (await client.put(SETTINGS, json={}, headers=storefront(issued))).status_code == 401


async def test_open_access_mode_selects_the_tenant(client: AsyncClient, open_access: None) -> None:
    issued = await make_tenant("acme")
    headers = {"X-Open-Tenant": str(issued.tenant.id)}

    saved = await client.put(SETTINGS, json={"title": "Open"}, headers=headers)

    assert saved.status_code == 200 and saved.json()["title"] == "Open"


async def test_tenants_never_see_each_others_settings(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    rival = await make_tenant("rival")
    await client.put(SETTINGS, json={"title": "Acme Bot", "primary_color": "#000000"}, headers=bearer(acme))

    rival_public = (await client.get(CONFIG, headers=storefront(rival))).json()
    rival_own = (await client.get(SETTINGS, headers=bearer(rival))).json()

    assert rival_public["title"] == "Rival assistant" and rival_public["colors"]["primary"] == "#1d4ed8"
    assert rival_own["title"] is None


async def test_admin_round_trip_is_audited_with_old_and_new_values(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    saved = await client.put(admin_url(issued), json=FULL, headers=admin())

    assert saved.status_code == 200, saved.text
    assert (await client.get(admin_url(issued), headers=admin())).json() == saved.json()
    assert (await client.get(SETTINGS, headers=bearer(issued))).json()["title"] == "Shop Helper"
    async with SessionFactory() as session:
        entry = await session.scalar(select(AuditLog).where(AuditLog.action == "widget.update"))
    assert entry is not None and entry.tenant_id == issued.tenant.id
    assert entry.details["primary_color"] == {"old": "#1d4ed8", "new": "#7c3aed"}
    assert entry.details["theme"] == {"old": "solid", "new": "gradient"}
    assert "updated_at" not in entry.details


async def test_admin_audit_lists_only_changed_fields_and_skips_no_ops(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    await client.put(admin_url(issued), json=FULL, headers=admin())
    await client.put(admin_url(issued), json=FULL, headers=admin())  # identical: no new row
    await client.put(admin_url(issued), json={**FULL, "title": "Renamed"}, headers=admin())

    async with SessionFactory() as session:
        entries = list(
            await session.scalars(
                select(AuditLog).where(AuditLog.action == "widget.update").order_by(AuditLog.created_at)
            )
        )
    assert len(entries) == 2
    assert entries[1].details == {"title": {"old": "Shop Helper", "new": "Renamed"}}


async def test_admin_endpoints_need_admin_credentials_and_a_real_tenant(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    assert (await client.get(admin_url(issued))).status_code == 401
    assert (await client.put(admin_url(issued), json={}, headers=bearer(issued))).status_code == 401
    missing = "/api/v1/admin/tenants/00000000-0000-0000-0000-000000000000/widget"
    assert (await client.get(missing, headers=admin())).status_code == 404
    assert (await client.put(missing, json={}, headers=admin())).status_code == 404
    bad = await client.put(admin_url(issued), json={"logo_url": "http://x.test/a.png"}, headers=admin())
    assert bad.status_code == 422


async def test_deleting_a_tenant_removes_its_settings(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    await client.put(SETTINGS, json=FULL, headers=bearer(issued))

    deleted = await client.delete(
        f"/api/v1/admin/tenants/{issued.tenant.id}", params={"confirm_slug": "acme"}, headers=admin()
    )

    assert deleted.status_code == 204
    async with SessionFactory() as session:
        assert await session.get(WidgetSettings, issued.tenant.id) is None
        assert await session.get(Tenant, issued.tenant.id) is None
