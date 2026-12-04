"""Reads a store's order feed with the configured format, pagination and incremental parameter."""

from datetime import datetime
from typing import Any

from app.core.config import get_settings
from app.integrations.orders_extract import order_list
from app.integrations.orders_mapping import OrdersMappingSpec
from app.integrations.pagination import FeedRead, PaginationConfig, fetch_pages, with_query


def incremental_url(url: str, param: str | None, since: datetime | None) -> str:
    """Adds the store's "updated since" filter (ISO-8601, UTC) when a previous sync exists."""
    if not param or since is None:
        return url
    return with_query(url, {param: since.isoformat().replace("+00:00", "Z")})


async def read_orders_feed(
    url: str,
    headers: dict[str, str],
    *,
    response_format: str,
    pagination: PaginationConfig | None,
    spec: OrdersMappingSpec,
    first_page_only: bool = False,
) -> FeedRead:
    wrap = response_format == "xml"

    def count(payload: Any) -> int:
        return len(order_list(payload, spec, wrap_single=wrap) or [])

    return await fetch_pages(
        url,
        headers,
        response_format=response_format,
        pagination=pagination,
        count_items=count,
        deadline_seconds=get_settings().sync_deadline_seconds,
        first_page_only=first_page_only,
    )
