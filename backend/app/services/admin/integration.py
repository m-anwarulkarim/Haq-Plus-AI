import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.client import IntegrationError
from app.integrations.ssrf import UnsafeUrlError
from app.models import Integration
from app.schemas.integration import (
    ConnectionTestIn,
    IntegrationIn,
    SuggestionOut,
    SyncResultOut,
    SyncRunOut,
)
from app.schemas.orders_sync import OrdersSyncResultOut
from app.services import integration_service, orders_sync, sync_runs
from app.services.admin import audit
from app.services.admin.errors import ConflictError, InvalidRequestError, NotFoundError
from app.services.admin.tenants import get_tenant
from app.services.sync_lock import SyncAlreadyRunningError


class SyncFailedError(Exception):
    """The store API could not be read; mapped to 502 by the router."""


class NotConfiguredError(Exception):
    """The tenant has no store connection yet; mapped to 409 by the router."""


async def read_integration(session: AsyncSession, tenant_id: uuid.UUID) -> Integration | None:
    await get_tenant(session, tenant_id)
    return await integration_service.get_integration(session, tenant_id)


def _settings_view(integration: Integration | None) -> dict[str, object]:
    if integration is None:
        return {}
    return {
        "products_url": integration.products_url,
        "orders_url": integration.orders_url,
        "auth_header_name": integration.auth_header_name,
        "products_mapping": integration.products_mapping,
        "response_format": integration.response_format,
        "pagination": integration.pagination,
        "categories_url": integration.categories_url,
        "sync_interval_minutes": integration.sync_interval_minutes,
        "validate_url": integration.validate_url,
        "orders_sync_url": integration.orders_sync_url,
        "orders_mapping": integration.orders_mapping,
        "orders_pagination": integration.orders_pagination,
        "orders_sync_interval_minutes": integration.orders_sync_interval_minutes,
        "orders_updated_since_param": integration.orders_updated_since_param,
    }


async def save_integration(
    session: AsyncSession, tenant_id: uuid.UUID, data: IntegrationIn
) -> Integration:
    await get_tenant(session, tenant_id)
    existing = await integration_service.get_integration(session, tenant_id)
    before = _settings_view(existing)
    try:
        integration = await integration_service.save_integration(
            session, tenant_id, data, commit=False
        )
    except UnsafeUrlError as exc:
        raise InvalidRequestError(str(exc)) from exc

    after = _settings_view(integration)
    diff = audit.changes(before, after, after)
    audit.record(
        session,
        action="integration.save",
        entity_type="integration",
        entity_id=integration.id,
        tenant_id=tenant_id,
        summary="Saved store connection" if existing is None else "Updated store connection",
        details={"created": existing is None, "changes": diff, "credentials_changed": data.auth_token is not None},
    )
    await session.commit()
    return integration


async def delete_integration(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    await get_tenant(session, tenant_id)
    integration = await integration_service.get_integration(session, tenant_id)
    if integration is None:
        raise NotFoundError("Integration")
    audit.record(
        session,
        action="integration.delete",
        entity_type="integration",
        entity_id=integration.id,
        tenant_id=tenant_id,
        summary="Removed store connection",
        details=_settings_view(integration),
    )
    await session.delete(integration)
    await session.commit()


async def sync_products(session: AsyncSession, tenant_id: uuid.UUID) -> SyncResultOut:
    await get_tenant(session, tenant_id)
    integration = await integration_service.get_integration(session, tenant_id)
    try:
        result = await integration_service.sync_products(session, tenant_id)
    except integration_service.IntegrationNotConfiguredError as exc:
        raise NotConfiguredError from exc
    except SyncAlreadyRunningError as exc:
        raise ConflictError("A sync is already running") from exc
    except (IntegrationError, UnsafeUrlError) as exc:
        audit.record(
            session,
            action="integration.sync",
            entity_type="integration",
            entity_id=integration.id if integration else None,
            tenant_id=tenant_id,
            summary="Product sync failed",
            details={"ok": False, "error": str(exc)[:500]},
        )
        await session.commit()
        raise SyncFailedError(str(exc)) from exc

    audit.record(
        session,
        action="integration.sync",
        entity_type="integration",
        entity_id=integration.id if integration else None,
        tenant_id=tenant_id,
        summary=(
            f"Synced products ({result.created} new, {result.updated} updated"
            f"{'' if result.complete else ', partial'})"
        ),
        details={"ok": True, **result.model_dump()},
    )
    await session.commit()
    return result


async def audit_suggestion(
    session: AsyncSession, tenant_id: uuid.UUID, body: ConnectionTestIn, suggestion: SuggestionOut
) -> None:
    audit.record(
        session,
        action="integration.suggest_mapping",
        entity_type="integration",
        tenant_id=tenant_id,
        summary="Asked the AI to suggest a field mapping",
        details={
            "products_url": str(body.products_url),
            "response_format": body.response_format,
            "confidence": suggestion.confidence,
        },
    )
    await session.commit()


async def audit_import(
    session: AsyncSession, tenant_id: uuid.UUID, filename: str | None, replace: bool, result: SyncResultOut
) -> None:
    audit.record(
        session,
        action="product.import",
        entity_type="product",
        tenant_id=tenant_id,
        summary=f"Imported products from a file ({result.created} new, {result.updated} updated)",
        details={"file": (filename or "")[:200], "replace": replace, **result.model_dump()},
    )
    await session.commit()


async def sync_orders(session: AsyncSession, tenant_id: uuid.UUID) -> OrdersSyncResultOut:
    """Orders feed sync with an audit row (the translated errors are the router's concern)."""
    await get_tenant(session, tenant_id)
    integration = await integration_service.get_integration(session, tenant_id)
    try:
        result = await orders_sync.sync_orders(session, tenant_id)
    except SyncAlreadyRunningError as exc:
        raise ConflictError("A sync is already running") from exc
    except orders_sync.OrdersFeedNotConfiguredError as exc:
        raise NotConfiguredError from exc
    except (IntegrationError, UnsafeUrlError) as exc:
        audit.record(
            session,
            action="integration.orders_sync",
            entity_type="integration",
            entity_id=integration.id if integration else None,
            tenant_id=tenant_id,
            summary="Orders sync failed",
            details={"ok": False, "error": str(exc)[:500]},
        )
        await session.commit()
        raise SyncFailedError(str(exc)) from exc
    audit.record(
        session,
        action="integration.orders_sync",
        entity_type="integration",
        entity_id=integration.id if integration else None,
        tenant_id=tenant_id,
        summary=f"Synced orders ({result.created} new, {result.updated} updated)",
        details={"ok": True, **result.model_dump()},
    )
    await session.commit()
    return result


async def list_sync_runs(
    session: AsyncSession, tenant_id: uuid.UUID, limit: int, kind: str | None = None
) -> list[SyncRunOut]:
    await get_tenant(session, tenant_id)
    runs = await sync_runs.list_runs(session, tenant_id, limit, kind)
    return [SyncRunOut.model_validate(r) for r in runs]
