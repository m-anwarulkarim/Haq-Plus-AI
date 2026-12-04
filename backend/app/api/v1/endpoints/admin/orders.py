import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import SessionDep
from app.api.v1.endpoints.admin.params import PageDep
from app.schemas.admin.common import Page
from app.schemas.admin.orders import (
    AdminOrderDetail,
    AdminOrderListItem,
    OrderPiiOut,
    OrderStatus,
    OrderUpdate,
)
from app.schemas.order import FulfillmentStatus, OrderSource, PaymentStatus
from app.services.admin import orders as order_admin

router = APIRouter(prefix="/orders", tags=["admin"])


@router.get("", response_model=Page[AdminOrderListItem])
async def list_orders(
    session: SessionDep,
    params: PageDep,
    tenant_id: uuid.UUID | None = None,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    fulfillment_status: FulfillmentStatus | None = None,
    payment_status: PaymentStatus | None = None,
    source: OrderSource | None = None,
) -> Page[AdminOrderListItem]:
    items, total = await order_admin.list_orders(
        session,
        params,
        tenant_id=tenant_id,
        status=status_filter,
        search=search,
        date_from=date_from,
        date_to=date_to,
        fulfillment_status=fulfillment_status,
        payment_status=payment_status,
        source=source,
    )
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/{order_id}", response_model=AdminOrderDetail)
async def read_order(order_id: uuid.UUID, session: SessionDep) -> AdminOrderDetail:
    return await order_admin.get_order(session, order_id)


@router.get("/{order_id}/pii", response_model=OrderPiiOut)
async def read_order_pii(order_id: uuid.UUID, session: SessionDep) -> OrderPiiOut:
    return await order_admin.view_pii(session, order_id)


@router.post("/{order_id}/retry-push", response_model=AdminOrderDetail)
async def retry_order_push(order_id: uuid.UUID, session: SessionDep) -> AdminOrderDetail:
    return await order_admin.retry_push(session, order_id)


@router.patch("/{order_id}", response_model=AdminOrderDetail)
async def update_order(
    order_id: uuid.UUID, body: OrderUpdate, session: SessionDep
) -> AdminOrderDetail:
    return await order_admin.update_order(session, order_id, body)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order(order_id: uuid.UUID, session: SessionDep) -> Response:
    await order_admin.delete_order(session, order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
