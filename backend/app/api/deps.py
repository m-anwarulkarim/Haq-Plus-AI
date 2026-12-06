import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.rate_limit import get_storefront_limiter
from app.core.security import PUBLIC_KEY_PREFIX, SECRET_KEY_PREFIX, hash_secret
from app.db.session import get_session
from app.models import ApiKey, Tenant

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


def _unauthorized() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing API key")


def _context_for(tenant: Tenant | None, api_key_id: uuid.UUID | None) -> TenantContext:
    if tenant is None:
        raise _unauthorized()
    if not tenant.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is suspended")
    return TenantContext(
        tenant_id=tenant.id,
        api_key_id=api_key_id,
        tenant_name=tenant.name,
        chat_enabled=tenant.chat_enabled,
        image_search_enabled=tenant.image_search_enabled,
        live_call_enabled=tenant.live_call_enabled,
        web_push_enabled=tenant.web_push_enabled,
        merchant_ai_enabled=tenant.merchant_ai_enabled,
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


def require_chat_enabled(ctx: StorefrontTenant) -> None:
    if not ctx.chat_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chat is disabled for this account")


def require_image_search_enabled(ctx: StorefrontTenant) -> None:
    require_chat_enabled(ctx)
    if not ctx.image_search_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Image search is disabled for this account")


def check_live_call_enabled(ctx: TenantContext) -> None:
    if not ctx.live_call_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "LIVE_CALL_DISABLED")
