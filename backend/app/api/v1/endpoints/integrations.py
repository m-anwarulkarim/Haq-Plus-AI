from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import AdminTenant, SessionDep
from app.api.v1 import connect_support
from app.integrations.client import IntegrationError
from app.integrations.image_embedder import ImageEmbedder, get_image_embedder
from app.integrations.ssrf import UnsafeUrlError
from app.schemas.integration import (
    ConnectionTestIn,
    IntegrationIn,
    IntegrationOut,
    PreviewOut,
    SuggestionOut,
    SyncResultOut,
    SyncRunOut,
)
from app.services import image_search_service, integration_service, sync_runs
from app.services.sync_lock import SyncAlreadyRunningError

router = APIRouter(prefix="/integrations", tags=["integrations"])


def _to_out(integration: integration_service.Integration) -> IntegrationOut:
    return IntegrationOut.from_integration(integration)


@router.get("", response_model=IntegrationOut | None)
async def read_integration(ctx: AdminTenant, session: SessionDep) -> IntegrationOut | None:
    integration = await integration_service.get_integration(session, ctx.tenant_id)
    return _to_out(integration) if integration else None


@router.put("", response_model=IntegrationOut)
async def save_integration(
    data: IntegrationIn, ctx: AdminTenant, session: SessionDep
) -> IntegrationOut:
    try:
        integration = await integration_service.save_integration(session, ctx.tenant_id, data)
    except UnsafeUrlError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _to_out(integration)


@router.post("/sync", response_model=SyncResultOut)
async def sync_products(
    ctx: AdminTenant,
    session: SessionDep,
    background_tasks: BackgroundTasks,
    embedder: ImageEmbedder = Depends(get_image_embedder),
) -> SyncResultOut:
    try:
        result = await integration_service.sync_products(session, ctx.tenant_id)
        background_tasks.add_task(
            image_search_service.run_background_indexing, ctx.tenant_id, embedder
        )
        return result
    except integration_service.IntegrationNotConfiguredError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Configure your store API first") from exc
    except SyncAlreadyRunningError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "A sync is already running") from exc
    except (IntegrationError, UnsafeUrlError) as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


@router.post("/preview", response_model=PreviewOut)
async def preview(body: ConnectionTestIn, ctx: AdminTenant, session: SessionDep) -> PreviewOut:
    return await connect_support.preview(session, ctx.tenant_id, body)


@router.post("/suggest-mapping", response_model=SuggestionOut)
async def suggest_mapping(
    body: ConnectionTestIn,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> SuggestionOut:
    return await connect_support.suggest(session, ctx.tenant_id, body, runtime)


@router.get("/sync-runs", response_model=list[SyncRunOut])
async def list_sync_runs(
    ctx: AdminTenant,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    kind: Annotated[Literal["products", "orders"] | None, Query()] = None,
) -> list[SyncRunOut]:
    runs = await sync_runs.list_runs(session, ctx.tenant_id, limit, kind)
    return [SyncRunOut.model_validate(run) for run in runs]
