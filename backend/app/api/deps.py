import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.rate_limit import get_storefront_limiter
from app.core.security import PUBLIC_KEY_PREFIX, SECRET_KEY_PREFIX, hash_secret
from app.db.session import get_session
from app.models import ApiKey, Tenant
from app.models.tenant import DEFAULT_MERCHANT_AI_FEATURES, DEFAULT_PORTAL_MENUS

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@dataclass(frozen=True)
class TenantContext:
    tenant_id: uuid.UUID
    api_key_id: uuid.UUID | None = None  # None when the dashboard is opened via X-Open-Tenant
    tenant_name: str = ""
    chat_enabled: bool = True
    image_search_enabled: bool = True
    live_call_enabled: bool = True
    web_push_enabled: bool = True
    merchant_ai_enabled: bool = True
    plan_name: str = "Enterprise AI"
    monthly_fee_bdt: int = 1490
    subscription_expires_at: datetime | None = None
    is_subscription_expired: bool = False
    merchant_ai_features: dict[str, bool] = field(default_factory=lambda: dict(DEFAULT_MERCHANT_AI_FEATURES))
    portal_menus: list[str] = field(default_factory=lambda: list(DEFAULT_PORTAL_MENUS))


def _unauthorized() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing API key")


def _context_for(tenant: Tenant | None, api_key_id: uuid.UUID | None) -> TenantContext:
    if tenant is None:
        raise _unauthorized()
    if not tenant.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is suspended")

    raw_features = tenant.merchant_ai_features if isinstance(tenant.merchant_ai_features, dict) else {}
    merged_features = {k: bool(raw_features.get(k, v)) for k, v in DEFAULT_MERCHANT_AI_FEATURES.items()}
    raw_menus = tenant.portal_menus if isinstance(tenant.portal_menus, list) else DEFAULT_PORTAL_MENUS
    exp = tenant.subscription_expires_at
    is_expired = bool(exp is not None and exp <= datetime.now(UTC))

    return TenantContext(
        tenant_id=tenant.id,
        api_key_id=api_key_id,
        tenant_name=tenant.name,
        chat_enabled=tenant.chat_enabled,
        image_search_enabled=tenant.image_search_enabled,
        live_call_enabled=tenant.live_call_enabled,
        web_push_enabled=tenant.web_push_enabled,
        merchant_ai_enabled=tenant.merchant_ai_enabled,
        plan_name=tenant.plan_name or "Enterprise AI",
        monthly_fee_bdt=tenant.monthly_fee_bdt or 1490,
        subscription_expires_at=exp,
        is_subscription_expired=is_expired,
        merchant_ai_features=merged_features,
        portal_menus=[str(m) for m in raw_menus],
    )


async def get_storefront_tenant(
    session: SessionDep,
    x_public_key: Annotated[str | None, Header()] = None,
) -> TenantContext:
    """Public key: identifies the tenant for customer-facing widget calls."""
    if not x_public_key or not x_public_key.startswith(PUBLIC_KEY_PREFIX):
        raise _unauthorized()
    row = await session.scalar(
        select(ApiKey).where(ApiKey.public_key == x_public_key, ApiKey.is_active.is_(True))
    )
    if row is None:
        raise _unauthorized()
    return _context_for(await session.get(Tenant, row.tenant_id), row.id)


async def _open_tenant_context(session: AsyncSession, raw_tenant_id: str) -> TenantContext:
    try:
        tenant_id = uuid.UUID(raw_tenant_id)
    except ValueError as exc:
        raise _unauthorized() from exc
    return _context_for(await session.get(Tenant, tenant_id), None)


async def get_admin_tenant(
    session: SessionDep,
    settings: SettingsDep,
    authorization: Annotated[str | None, Header()] = None,
    x_open_tenant: Annotated[str | None, Header()] = None,
) -> TenantContext:
    """Secret key (Bearer): full tenant access for dashboard and server-to-server calls.

    In open-access mode (no Authorization header) `X-Open-Tenant: <tenant uuid>` selects the tenant.
    """
    if settings.open_access and authorization is None and x_open_tenant:
        return await _open_tenant_context(session, x_open_tenant)

    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.startswith(SECRET_KEY_PREFIX):
        raise _unauthorized()
    row = await session.scalar(
        select(ApiKey).where(ApiKey.secret_hash == hash_secret(token), ApiKey.is_active.is_(True))
    )
    if row is None:
        raise _unauthorized()
    return _context_for(await session.get(Tenant, row.tenant_id), row.id)


StorefrontTenant = Annotated[TenantContext, Depends(get_storefront_tenant)]
AdminTenant = Annotated[TenantContext, Depends(get_admin_tenant)]


async def enforce_storefront_rate_limit(ctx: StorefrontTenant) -> None:
    retry_after = get_storefront_limiter().retry_after(str(ctx.api_key_id or ctx.tenant_id))
    if retry_after is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests",
            headers={"Retry-After": str(retry_after)},
        )


def require_active_ai_subscription(ctx: TenantContext) -> None:
    if ctx.is_subscription_expired:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "AI_SUBSCRIPTION_EXPIRED")


def require_chat_enabled(ctx: StorefrontTenant) -> None:
    require_active_ai_subscription(ctx)
    if not ctx.chat_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chat is disabled for this account")


def require_image_search_enabled(ctx: StorefrontTenant) -> None:
    require_chat_enabled(ctx)
    if not ctx.image_search_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Image search is disabled for this account")


def check_live_call_enabled(ctx: TenantContext) -> None:
    require_active_ai_subscription(ctx)
    if not ctx.live_call_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "LIVE_CALL_DISABLED")
