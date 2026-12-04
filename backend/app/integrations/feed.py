"""Reads a store's product and category feeds with the configured format and pagination."""

from collections.abc import Callable
from typing import Any

from app.core.config import get_settings
from app.integrations.mapping import list_items
from app.integrations.mapping_spec import MappingSpec
from app.integrations.pagination import FeedRead, PaginationConfig, fetch_pages
from app.integrations.paths import as_list, get_path


def wraps_single(response_format: str) -> bool:
    """XML collapses a one-element list into a single object."""
    return response_format == "xml"


def _product_counter(spec: MappingSpec, response_format: str) -> Callable[[Any], int]:
    wrap = wraps_single(response_format)
    return lambda payload: len(list_items(payload, spec, wrap_single=wrap) or [])


async def read_products_feed(
    url: str,
    headers: dict[str, str],
    *,
    response_format: str,
    pagination: PaginationConfig | None,
    spec: MappingSpec,
    first_page_only: bool = False,
) -> FeedRead:
    return await fetch_pages(
        url,
        headers,
        response_format=response_format,
        pagination=pagination,
        count_items=_product_counter(spec, response_format),
        deadline_seconds=get_settings().sync_deadline_seconds,
        first_page_only=first_page_only,
    )


async def read_categories_feed(
    url: str, headers: dict[str, str], *, response_format: str, spec: MappingSpec
) -> Any:
    """First page of the categories feed (categories lists are small); raises IntegrationError."""
    items_path = spec.category_feed.items_path if spec.category_feed else ""
    read = await fetch_pages(
        url,
        headers,
        response_format=response_format,
        pagination=None,
        count_items=lambda payload: len(as_list(get_path(payload, items_path))),
        deadline_seconds=get_settings().sync_deadline_seconds,
        first_page_only=True,
    )
    return read.payloads[0] if read.payloads else None
