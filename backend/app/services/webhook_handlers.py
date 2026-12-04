"""What each inbound store event does. Handlers do database work only (no network calls)."""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.errors import IntegrationError
from app.integrations.mapping import extract_items_report
from app.integrations.mapping_spec import MappingSpec, resolve_mapping
from app.integrations.normalize import clean_text
from app.integrations.orders_extract import extract_orders
from app.integrations.orders_mapping import resolve_orders_mapping
from app.integrations.paths import get_path
from app.models import Integration, Product, ProductVariant, Tenant
from app.models.product import MANUAL_EXTERNAL_ID_PREFIX
from app.services import catalog_sync, inventory_updates, order_import, sync_runs

MAX_EVENT_ITEMS = 500


class WebhookPayloadError(Exception):
    """The event body is malformed or cannot be applied; mapped to 422 and a 'failed' event row."""


@dataclass(frozen=True)
class HandlerResult:
    status: str = "processed"  # or "ignored"
    note: str | None = None


@dataclass(frozen=True)
class EventContext:
    session: AsyncSession
    tenant_id: uuid.UUID
    integration: Integration
    data: Any


Handler = Callable[[EventContext], Awaitable[HandlerResult]]


def _objects(data: Any) -> list[Any]:
    items = data if isinstance(data, list) else [data]
    if not items or data is None:
        raise WebhookPayloadError("data is empty")
    if len(items) > MAX_EVENT_ITEMS:
        raise WebhookPayloadError(f"at most {MAX_EVENT_ITEMS} items per event")
    return items


def _products_spec(integration: Integration) -> MappingSpec:
    try:
        return resolve_mapping(integration.products_mapping)
    except IntegrationError as exc:
        raise WebhookPayloadError(str(exc)) from exc


async def _record_catalog_run(ctx: EventContext, counts: dict[str, int]) -> None:
    await sync_runs.record_completed_run(
        ctx.session, ctx.tenant_id, trigger="webhook", kind="products", counts=counts
    )


async def product_upserted(ctx: EventContext) -> HandlerResult:
    spec = _products_spec(ctx.integration)
    report = extract_items_report(_objects(ctx.data), spec)
    if not report.products:
        raise WebhookPayloadError("No valid product in the event; check the products mapping")
    persisted = await catalog_sync.persist_report(
        ctx.session,
        ctx.tenant_id,
        report,
        synced_at=datetime.now(UTC),
        sync_categories=bool(spec.categories),
        sync_variants=spec.variants is not None,
        deactivate_missing=False,  # an event never deactivates other products
        prune_variants=True,
    )
    await _record_catalog_run(
        ctx,
        {
            "created": persisted.created,
            "updated": persisted.updated,
            "skipped": report.skipped + persisted.skipped_manual,
            "variants": persisted.variants,
        },
    )
    return HandlerResult()


def _deletion_targets(items: list[Any], spec: MappingSpec) -> tuple[set[str], dict[str, set[str]]]:
    """(product ids to deactivate, {product id: variant ids to deactivate})."""
    products: set[str] = set()
    variants: dict[str, set[str]] = {}
    for item in items:
        if isinstance(item, dict):
            product_id = clean_text(get_path(item, spec.id), 200)
            variant_id = clean_text(item.get("variant_id"), 200)
        else:
            product_id, variant_id = clean_text(item, 200), None
        if product_id is None or product_id.startswith(MANUAL_EXTERNAL_ID_PREFIX):
            continue
        if variant_id:
            variants.setdefault(product_id, set()).add(variant_id)
        else:
            products.add(product_id)
    return products, variants


async def product_deleted(ctx: EventContext) -> HandlerResult:
    spec = _products_spec(ctx.integration)
    products, variants = _deletion_targets(_objects(ctx.data), spec)
    session, tenant_id = ctx.session, ctx.tenant_id
    deactivated = 0
    if products:
        rows = await session.scalars(
            update(Product)
            .where(Product.tenant_id == tenant_id, Product.external_id.in_(products))
            .values(is_active=False)
            .returning(Product.id)
        )
        product_ids = list(rows)
        deactivated += len(product_ids)
        if product_ids:
            await session.execute(
                update(ProductVariant)
                .where(ProductVariant.tenant_id == tenant_id, ProductVariant.product_id.in_(product_ids))
                .values(is_active=False)
            )
    for product_external_id, variant_ids in variants.items():
        found = await session.scalars(
            update(ProductVariant)
            .where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.external_id.in_(variant_ids),
                ProductVariant.product_id.in_(_product_id_select(tenant_id, product_external_id)),
            )
            .values(is_active=False)
            .returning(ProductVariant.id)
        )
        deactivated += len(list(found))
    if not deactivated:
        return HandlerResult("ignored", "No matching products")
    await _record_catalog_run(ctx, {"deactivated": deactivated})
    return HandlerResult()


def _product_id_select(tenant_id: uuid.UUID, external_id: str) -> Select[Any]:
    return select(Product.id).where(Product.tenant_id == tenant_id, Product.external_id == external_id)


async def inventory_updated(ctx: EventContext) -> HandlerResult:
    spec = _products_spec(ctx.integration)
    updates = inventory_updates.updates_from_objects(_objects(ctx.data), spec)
    if not updates:
        raise WebhookPayloadError("No inventory object with a product id in the event")
    result = await inventory_updates.apply_inventory_updates(ctx.session, ctx.tenant_id, updates)
    if not result.updated:
        return HandlerResult("ignored", "No matching products or no price/stock fields")
    await _record_catalog_run(ctx, {"updated": result.updated, "skipped": result.unknown})
    return HandlerResult()


async def order_event(ctx: EventContext) -> HandlerResult:
    try:
        spec = resolve_orders_mapping(ctx.integration.orders_mapping)
    except IntegrationError as exc:
        raise WebhookPayloadError(str(exc)) from exc
    report = extract_orders(_objects(ctx.data), spec)
    if not report.orders:
        raise WebhookPayloadError("No valid order in the event; check the orders mapping")
    tenant = await ctx.session.get(Tenant, ctx.tenant_id)
    result = await order_import.upsert_orders(
        ctx.session,
        ctx.tenant_id,
        report.orders,
        pii_retention_days=tenant.pii_retention_days if tenant else None,
    )
    if not (result.created or result.updated):
        raise WebhookPayloadError("The order has no total and no items, so it cannot be created")
    return HandlerResult()


async def resync_requested(ctx: EventContext) -> HandlerResult:
    if ctx.integration.sync_interval_minutes is None:
        return HandlerResult("ignored", "Automatic sync is not enabled; run a manual sync")
    ctx.integration.next_sync_at = datetime.now(UTC)
    return HandlerResult()


HANDLERS: dict[str, Handler] = {
    "product.upserted": product_upserted,
    "product.deleted": product_deleted,
    "inventory.updated": inventory_updated,
    "order.created": order_event,
    "order.updated": order_event,
    "catalog.resync_requested": resync_requested,
}
