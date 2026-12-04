import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import AdminTenant, SessionDep
from app.schemas.order import FulfillmentStatus, OrderOut, OrderSource, OrderStatus, PaymentStatus
from app.services import order_push, order_queries

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=list[OrderOut])
async def list_orders(
    ctx: AdminTenant,
    session: SessionDep,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    fulfillment_status: FulfillmentStatus | None = None,
    payment_status: PaymentStatus | None = None,
    source: OrderSource | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[OrderOut]:
    orders = await order_queries.list_orders(
        session,
        ctx.tenant_id,
        status=status_filter,
        fulfillment_status=fulfillment_status,
        payment_status=payment_status,
        source=source,
        limit=limit,
        offset=offset,
    )
    return [OrderOut.from_order(order) for order in orders]


@router.post("/{order_id}/retry-push", response_model=OrderOut)
async def retry_push(order_id: uuid.UUID, ctx: AdminTenant, session: SessionDep) -> OrderOut:
    """Sends a `failed` order to the store again (same Idempotency-Key, so never duplicated)."""
    try:
        await order_push.retry_push(session, ctx.tenant_id, order_id)
    except order_push.OrderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found") from exc
    except order_push.OrderNotRetryableError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only failed orders can be retried") from exc
    order = await order_queries.get_order(session, ctx.tenant_id, order_id)
    assert order is not None  # noqa: S101 - it was just retried
    return OrderOut.from_order(order)
