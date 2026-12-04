from fastapi import APIRouter

from app.api.deps import AdminTenant, SessionDep
from app.api.v1 import orders_feed_support
from app.schemas.orders_sync import OrdersPreviewIn, OrdersPreviewOut, OrdersSyncResultOut

router = APIRouter(prefix="/integrations/orders", tags=["integrations"])


@router.post("/sync", response_model=OrdersSyncResultOut)
async def sync_orders(ctx: AdminTenant, session: SessionDep) -> OrdersSyncResultOut:
    async with orders_feed_support.translated():
        return await orders_feed_support.sync(session, ctx.tenant_id)


@router.post("/preview", response_model=OrdersPreviewOut)
async def preview_orders(
    body: OrdersPreviewIn, ctx: AdminTenant, session: SessionDep
) -> OrdersPreviewOut:
    async with orders_feed_support.translated():
        return await orders_feed_support.preview(session, ctx.tenant_id, body)


