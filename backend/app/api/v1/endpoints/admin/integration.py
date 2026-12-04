import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import SessionDep
from app.api.v1 import connect_support, orders_feed_support
from app.integrations.image_embedder import ImageEmbedder, get_image_embedder
from app.schemas.integration import (
    ConnectionTestIn,
    IntegrationIn,
    IntegrationOut,
    PreviewOut,
    SuggestionOut,
    SyncResultOut,
    SyncRunOut,
)
from app.schemas.orders_sync import OrdersPreviewIn, OrdersPreviewOut, OrdersSyncResultOut
from app.services import image_search_service
from app.services.admin import integration as integration_admin
from app.services.admin.tenants import get_tenant

router = APIRouter(prefix="/tenants/{tenant_id}/integration", tags=["admin"])


@router.get("", response_model=IntegrationOut | None)
async def read_integration(tenant_id: uuid.UUID, session: SessionDep) -> IntegrationOut | None:
    integration = await integration_admin.read_integration(session, tenant_id)
    return IntegrationOut.from_integration(integration) if integration else None


@router.put("", response_model=IntegrationOut)
async def save_integration(
    tenant_id: uuid.UUID, body: IntegrationIn, session: SessionDep
) -> IntegrationOut:
    integration = await integration_admin.save_integration(session, tenant_id, body)
    return IntegrationOut.from_integration(integration)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_integration(tenant_id: uuid.UUID, session: SessionDep) -> Response:
    await integration_admin.delete_integration(session, tenant_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/sync", response_model=SyncResultOut)
async def sync_products(
    tenant_id: uuid.UUID,
    session: SessionDep,
    background_tasks: BackgroundTasks,
    embedder: ImageEmbedder = Depends(get_image_embedder),
) -> SyncResultOut:
    try:
        result = await integration_admin.sync_products(session, tenant_id)
    except integration_admin.NotConfiguredError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Configure the store API first") from exc
    except integration_admin.SyncFailedError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    background_tasks.add_task(image_search_service.run_background_indexing, tenant_id, embedder)
    return result


@router.post("/orders/sync", response_model=OrdersSyncResultOut)
async def sync_orders(tenant_id: uuid.UUID, session: SessionDep) -> OrdersSyncResultOut:
    try:
        return await integration_admin.sync_orders(session, tenant_id)
    except integration_admin.NotConfiguredError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Configure the orders feed first") from exc
    except integration_admin.SyncFailedError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


@router.post("/orders/preview", response_model=OrdersPreviewOut)
async def preview_orders(
    tenant_id: uuid.UUID, body: OrdersPreviewIn, session: SessionDep
) -> OrdersPreviewOut:
    await get_tenant(session, tenant_id)
    async with orders_feed_support.translated():
        return await orders_feed_support.preview(session, tenant_id, body)


@router.post("/preview", response_model=PreviewOut)
async def preview(tenant_id: uuid.UUID, body: ConnectionTestIn, session: SessionDep) -> PreviewOut:
    await get_tenant(session, tenant_id)
    return await connect_support.preview(session, tenant_id, body)


@router.post("/suggest-mapping", response_model=SuggestionOut)
async def suggest_mapping(
    tenant_id: uuid.UUID,
    body: ConnectionTestIn,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> SuggestionOut:
    await get_tenant(session, tenant_id)
    suggestion = await connect_support.suggest(session, tenant_id, body, runtime)
    await integration_admin.audit_suggestion(session, tenant_id, body, suggestion)
    return suggestion


@router.get("/sync-runs", response_model=list[SyncRunOut])
async def list_sync_runs(
    tenant_id: uuid.UUID,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    kind: Annotated[Literal["products", "orders"] | None, Query()] = None,
) -> list[SyncRunOut]:
    return await integration_admin.list_sync_runs(session, tenant_id, limit, kind)
