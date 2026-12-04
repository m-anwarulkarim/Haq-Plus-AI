"""Turns messy store values into the clean scalars we store. Unknown stays None; nothing is invented."""

import re
from datetime import UTC, datetime
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

MAX_PRICE = Decimal("9999999999.99")
MAX_STOCK = 2_000_000_000
CENTS = Decimal("0.01")
MAX_TAGS = 30
MAX_TAG_CHARS = 50
MAX_ATTRIBUTES_VALUE_CHARS = 300
EPOCH_MILLIS_THRESHOLD = 100_000_000_000
_THOUSANDS = re.compile(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$")
_CURRENCY_SYMBOLS = "৳$€£₹"


def clean_text(value: Any, limit: int) -> str | None:
    if value is None or isinstance(value, dict | list):
        return None
    text = " ".join(str(value).split()) if not isinstance(value, bool) else ""
    return text[:limit] or None


def clean_long_text(value: Any, limit: int) -> str | None:
    if value is None or isinstance(value, dict | list | bool):
        return None
    text = str(value).strip()
    return text[:limit] or None


def clean_url(value: Any, limit: int = 1000) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if urlsplit(candidate).scheme not in {"http", "https"} or " " in candidate:
        return None
    return candidate[:limit]


def parse_money(raw: Any, divisor: float | None = None) -> Decimal | None:
    if raw is None or isinstance(raw, bool | dict | list):
        return None
    text = str(raw).strip().strip(_CURRENCY_SYMBOLS).strip()
    if _THOUSANDS.match(text):
        text = text.replace(",", "")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    if divisor:
        amount = amount / Decimal(str(divisor))
    if not amount.is_finite() or amount < 0 or amount > MAX_PRICE:
        return None
    return amount.quantize(CENTS, rounding=ROUND_HALF_UP)


def parse_stock(raw: Any) -> int | None:
    """Non-negative integer stock, or None when absent/unparseable (unknown, not zero)."""
    if raw is None or isinstance(raw, bool | dict | list):
        return None
    try:
        amount = Decimal(str(raw).strip())
    except InvalidOperation:
        return None
    if not amount.is_finite():
        return None
    whole = max(amount, Decimal(0)).to_integral_value(rounding=ROUND_FLOOR)
    return int(min(whole, Decimal(MAX_STOCK)))


def parse_in_stock(raw: Any, true_values: list[Any]) -> bool | None:
    if raw is None or isinstance(raw, dict | list):
        return None
    accepted = {str(value).strip().lower() for value in true_values}
    return str(raw).strip().lower() in accepted


def derive_in_stock(explicit: bool | None, stock: int | None) -> bool | None:
    if explicit is not None:
        return explicit
    return None if stock is None else stock > 0


def parse_datetime(raw: Any) -> datetime | None:
    if raw is None or isinstance(raw, bool | dict | list):
        return None
    try:
        if isinstance(raw, int | float) or (isinstance(raw, str) and raw.strip().isdigit()):
            number = float(raw)
            return datetime.fromtimestamp(
                number / 1000 if number >= EPOCH_MILLIS_THRESHOLD else number, tz=UTC
            )
        parsed = datetime.fromisoformat(str(raw).strip().replace("Z", "+00:00"))
    except (ValueError, OverflowError, OSError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def parse_tags(raw: Any) -> list[str]:
    if isinstance(raw, str):
        parts: list[Any] = raw.split(",")
    elif isinstance(raw, list):
        parts = raw
    else:
        return []
    tags: list[str] = []
    for part in parts:
        tag = clean_text(part, MAX_TAG_CHARS)
        if tag and tag.lower() not in {t.lower() for t in tags}:
            tags.append(tag)
        if len(tags) >= MAX_TAGS:
            break
    return tags


def attribute_text(raw: Any) -> str | None:
    if isinstance(raw, list):
        joined = ", ".join(t for t in (clean_text(v, 100) for v in raw) if t)
        return joined[:MAX_ATTRIBUTES_VALUE_CHARS] or None
    return clean_text(raw, MAX_ATTRIBUTES_VALUE_CHARS)
