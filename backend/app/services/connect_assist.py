"""Connection preview: fetches only the first page of an UNSAVED config and shows what we would
import (parsed products, field coverage, warnings). Never writes products."""

from dataclasses import dataclass
from typing import Any

from app.core.crypto import decrypt
from app.integrations.errors import IntegrationError
from app.integrations.feed import read_categories_feed, read_products_feed, wraps_single
from app.integrations.mapping import ExtractionReport, extract_report, list_items
from app.integrations.mapping_parts import feed_categories
from app.integrations.mapping_spec import MappingSpec
from app.integrations.normalize import parse_money
from app.integrations.pagination import FeedRead
from app.integrations.paths import get_path
from app.integrations.sample import display_sample, find_list_paths
from app.models import Integration
from app.schemas.integration import ConnectionTestIn, FieldCoverage, PreviewOut, ProductPreview
from app.services import integration_service

PREVIEW_PRODUCTS = 10
CENTS_THRESHOLD = 1000

COVERAGE_FIELDS: dict[str, Any] = {
    "id": lambda p: True,
    "name": lambda p: True,
    "price": lambda p: True,
    "description": lambda p: bool(p.description),
    "image_url": lambda p: bool(p.image_url),
    "sku": lambda p: bool(p.sku),
    "brand": lambda p: bool(p.brand),
    "url": lambda p: bool(p.url),
    "compare_at_price": lambda p: p.compare_at_price is not None,
    "stock_quantity": lambda p: p.stock_quantity is not None,
    "in_stock": lambda p: p.in_stock is not None,
    "tags": lambda p: bool(p.tags),
    "categories": lambda p: bool(p.categories),
    "variants": lambda p: bool(p.variants),
    "attributes": lambda p: bool(p.attributes),
    "source_updated_at": lambda p: p.source_updated_at is not None,
}


class NoSavedConnectionError(Exception):
    """use_saved_token was requested but the tenant has no stored connection."""


@dataclass(frozen=True)
class Sample:
    """The first page of a store feed plus the spec used to read it."""

    read: FeedRead
    spec: MappingSpec
    headers: dict[str, str]
    wrap_single: bool

    @property
    def payload(self) -> Any:
        return self.read.payloads[0]

    @property
    def items(self) -> list[Any] | None:
        return list_items(self.payload, self.spec, wrap_single=self.wrap_single)


def request_headers(body: ConnectionTestIn, saved: Integration | None) -> dict[str, str]:
    if body.auth_token:
        return {body.auth_header_name: body.auth_token}
    if body.use_saved_token:
        if saved is None:
            raise NoSavedConnectionError
        if saved.auth_token_encrypted:
            return {body.auth_header_name: decrypt(saved.auth_token_encrypted)}
    return {}


async def fetch_sample(
    body: ConnectionTestIn, saved: Integration | None, spec: MappingSpec | None = None
) -> Sample:
    """First page only. Raises UnsafeUrlError (bad URL) or IntegrationError (store problem)."""
    categories_url = str(body.categories_url) if body.categories_url else None
    await integration_service.validate_public_urls([str(body.products_url), categories_url])
    headers = request_headers(body, saved)
    spec = spec or body.mapping or MappingSpec()
    read = await read_products_feed(
        str(body.products_url),
        headers,
        response_format=body.response_format,
        pagination=body.pagination,
        spec=spec,
        first_page_only=True,
    )
    return Sample(read, spec, headers, wraps_single(body.response_format))


def _price_warnings(report: ExtractionReport, items: list[Any], spec: MappingSpec) -> list[str]:
    warnings: list[str] = []
    unpriced = sum(
        1
        for item in items
        if isinstance(item, dict) and parse_money(get_path(item, spec.price), spec.price_divisor) is None
    )
    if unpriced:
        warnings.append(
            f"The price is missing or not a number in {unpriced} of {len(items)} items "
            f"(path '{spec.price}'); those items are skipped."
        )
    prices = [p.price for p in report.products]
    if (
        not spec.price_divisor
        and prices
        and all(p == p.to_integral_value() and p >= CENTS_THRESHOLD for p in prices)
    ):
        warnings.append(
            "All prices are whole numbers of 1000 or more. If the store sends amounts in the "
            "smallest unit (for example cents), set price_divisor to 100."
        )
    return warnings


def build_warnings(sample: Sample, report: ExtractionReport, categories_error: str | None) -> list[str]:
    spec, items = sample.spec, sample.items
    if items is None:
        paths = find_list_paths(sample.payload)
        hint = (
            " Lists found at: " + ", ".join(f"'{path}' ({count} items)" for path, count in paths)
            if paths
            else " No list of objects was found in the response."
        )
        return [f"No product list found at items_path '{spec.items_path}'.{hint}"]
    if not items:
        return ["The product list is empty."]
    warnings = _price_warnings(report, items, spec)
    if report.invalid:
        warnings.append(
            f"{report.invalid} of {len(items)} items were skipped (missing id, name or a valid price)."
        )
    if report.duplicates:
        warnings.append(f"{report.duplicates} items repeat an id already seen; only the last is kept.")
    if categories_error:
        warnings.append(f"The categories feed could not be read: {categories_error}")
    return warnings


def coverage_of(report: ExtractionReport, total: int) -> dict[str, FieldCoverage]:
    return {
        name: FieldCoverage(present=sum(1 for p in report.products if check(p)), total=total)
        for name, check in COVERAGE_FIELDS.items()
    }


async def _categories_payload(body: ConnectionTestIn, sample: Sample) -> tuple[Any, str | None]:
    if not (body.categories_url and sample.spec.category_feed):
        return None, None
    try:
        payload = await read_categories_feed(
            str(body.categories_url), sample.headers, response_format=body.response_format, spec=sample.spec
        )
    except IntegrationError as exc:
        return None, str(exc)
    return payload, None


async def build_preview(body: ConnectionTestIn, saved: Integration | None) -> PreviewOut:
    sample = await fetch_sample(body, saved)
    return await preview_from_sample(body, sample)


async def preview_from_sample(body: ConnectionTestIn, sample: Sample) -> PreviewOut:
    category_payload, categories_error = await _categories_payload(body, sample)
    items = sample.items
    report = extract_report(
        sample.payload, sample.spec, wrap_single=sample.wrap_single, category_payload=category_payload
    )
    response = sample.read.first_response
    return PreviewOut(
        http_status=response.status_code if response else 0,
        content_type=response.content_type if response else "",
        sample_raw=display_sample(items) if items else display_sample([sample.payload]),
        detected_items_count=len(items or []),
        parsed=[
            ProductPreview.model_validate(p.model_dump(exclude={"raw"}))
            for p in report.products[:PREVIEW_PRODUCTS]
        ],
        coverage=coverage_of(report, len(items or [])),
        warnings=build_warnings(sample, report, categories_error),
        categories_count=len(feed_categories(category_payload, sample.spec)) if category_payload else None,
    )
