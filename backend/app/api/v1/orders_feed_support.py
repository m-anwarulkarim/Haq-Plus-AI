"""Maps orders-feed service errors to HTTP responses (shared by the tenant and admin routers)."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.errors import IntegrationError
from app.integrations.ssrf import UnsafeUrlError
from app.schemas.orders_sync import OrdersPreviewIn, OrdersPreviewOut, OrdersSyncResultOut
from app.services import integration_service, orders_preview, orders_sync
from app.services.connect_assist import NoSavedConnectionError
from app.services.sync_lock import SyncAlreadyRunningError


@asynccontextmanager
async def translated() -> AsyncIterator[None]:
    try:
        yield
    except orders_sync.OrdersFeedNotConfiguredError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Configure the orders feed first") from exc
    except SyncAlreadyRunningError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "A sync is already running") from exc
    except NoSavedConnectionError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No saved connection to take the token from"
        ) from exc
    except UnsafeUrlError as exc:
        raise HTTPException(422, str(exc)) from exc
    except IntegrationError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


async def sync(session: AsyncSession, tenant_id: uuid.UUID) -> OrdersSyncResultOut:
    return await orders_sync.sync_orders(session, tenant_id)


async def preview(
    session: AsyncSession, tenant_id: uuid.UUID, body: OrdersPreviewIn
) -> OrdersPreviewOut:
    saved = await integration_service.get_integration(session, tenant_id)
    return await orders_preview.build_orders_preview(body, saved)
