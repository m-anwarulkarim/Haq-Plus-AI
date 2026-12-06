"""Per-tenant widget appearance: stored values merged over defaults, validated upserts."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant, WidgetSettings
from app.schemas.widget import (
    PublicWidgetConfig,
    WidgetColors,
    WidgetDefaults,
    WidgetGreeting,
    WidgetLeadFields,
    WidgetSettingsIn,
    WidgetSettingsOut,
)
from app.services import widget_contrast
from app.services.admin import audit
from app.services.admin.errors import NotFoundError

DEFAULT_PRIMARY = "#1d4ed8"
DEFAULT_ACCENT = "#f59e0b"
DEFAULT_GREETING_EN = "Hi! Ask me about products or place an order."
DEFAULT_GREETING_BN = "হ্যালো! পণ্য সম্পর্কে জানতে বা অর্ডার করতে আমাকে জিজ্ঞেস করুন।"
EDITABLE_FIELDS = (
    "primary_color",
    "accent_color",
    "title",
    "greeting_en",
    "greeting_bn",
    "launcher_label",
    "position",
    "logo_url",
    "default_language",
    "theme",
    "require_name",
    "require_phone",
    "require_email",
    "lead_fields_locked",
)
FIELD_DEFAULTS: dict[str, Any] = {
    "primary_color": DEFAULT_PRIMARY,
    "accent_color": DEFAULT_ACCENT,
    "position": "right",
    "default_language": "auto",
    "theme": "solid",
    "require_name": True,
    "require_phone": True,
    "require_email": False,
    "lead_fields_locked": False,
}


def _defaults(tenant: Tenant) -> WidgetDefaults:
    return WidgetDefaults(
        title=f"{tenant.name} assistant", greeting_en=DEFAULT_GREETING_EN, greeting_bn=DEFAULT_GREETING_BN
    )


def _values(row: WidgetSettings | None) -> dict[str, Any]:
    """Editable values with the fixed defaults filled in; free texts stay None when unset."""
    out: dict[str, Any] = {}
    for field in EDITABLE_FIELDS:
        val = getattr(row, field) if row is not None else None
        out[field] = val if val is not None else FIELD_DEFAULTS.get(field)
    return out


async def _tenant(session: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFoundError("Tenant")
    return tenant


def _chosen(color: str, default: str) -> str | None:
    """Only colours the owner picked are checked; the built-in defaults are not nagged about."""
    return None if color == default else color


def _settings_out(tenant: Tenant, row: WidgetSettings | None) -> WidgetSettingsOut:
    values = _values(row)
    return WidgetSettingsOut(
        **values,
        updated_at=row.updated_at if row is not None else None,
        warnings=widget_contrast.warnings_for(
            _chosen(values["primary_color"], DEFAULT_PRIMARY), _chosen(values["accent_color"], DEFAULT_ACCENT)
        ),
        defaults=_defaults(tenant),
    )


async def get_settings(session: AsyncSession, tenant_id: uuid.UUID) -> WidgetSettingsOut:
    tenant = await _tenant(session, tenant_id)
    return _settings_out(tenant, await session.get(WidgetSettings, tenant_id))


def public_config(tenant: Tenant, row: WidgetSettings | None) -> PublicWidgetConfig:
    values = _values(row)
    defaults = _defaults(tenant)
    return PublicWidgetConfig(
        title=values["title"] or defaults.title,
        greeting=WidgetGreeting(
            en=values["greeting_en"] or defaults.greeting_en,
            bn=values["greeting_bn"] or defaults.greeting_bn,
        ),
        launcher_label=values["launcher_label"],
        position=values["position"],
        logo_url=values["logo_url"],
        default_language=values["default_language"],
        theme=values["theme"],
        colors=WidgetColors(primary=values["primary_color"], accent=values["accent_color"]),
        lead_fields=WidgetLeadFields(
            require_name=bool(values["require_name"]),
            require_phone=bool(values["require_phone"]),
            require_email=bool(values["require_email"]),
        ),
        chat_enabled=tenant.chat_enabled,
        image_search_enabled=tenant.chat_enabled and tenant.image_search_enabled,
    )


async def get_public_config(session: AsyncSession, tenant_id: uuid.UUID) -> PublicWidgetConfig:
    tenant = await _tenant(session, tenant_id)
    return public_config(tenant, await session.get(WidgetSettings, tenant_id))


async def replace_settings(
    session: AsyncSession, tenant_id: uuid.UUID, data: WidgetSettingsIn, *, audited: bool = False
) -> WidgetSettingsOut:
    """Full replace of the editable fields; omitted or null ones return to their defaults."""
    tenant = await _tenant(session, tenant_id)
    row = await session.get(WidgetSettings, tenant_id)
    before = _values(row)
    if row is None:
        row = WidgetSettings(tenant_id=tenant_id)
        session.add(row)
    locked_by_admin = not audited and row is not None and bool(row.lead_fields_locked)
    lead_fields = {"require_name", "require_phone", "require_email", "lead_fields_locked"}
    for field in EDITABLE_FIELDS:
        if field in lead_fields and locked_by_admin:
            continue
        if field == "lead_fields_locked" and not audited:
            continue
        val = getattr(data, field)
        setattr(row, field, val if val is not None else FIELD_DEFAULTS.get(field))
    after = _values(row)
    diff = audit.changes(before, after, EDITABLE_FIELDS)
    if audited and diff:
        audit.record(
            session,
            action="widget.update",
            entity_type="widget_settings",
            entity_id=tenant_id,
            tenant_id=tenant_id,
            summary=f"Updated widget {', '.join(diff)} of tenant {tenant.name}",
            details=diff,
        )
    await session.commit()
    await session.refresh(row)
    return _settings_out(tenant, row)
