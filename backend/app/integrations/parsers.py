"""Bounded parsers that turn a store response body into plain Python data.

Every parser enforces limits on input size, nesting depth and element count so a hostile or
broken feed cannot exhaust memory or CPU. Raises IntegrationError with a safe message.
"""

import csv
import io
import json
from typing import Any
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml import ElementTree as SafeElementTree

from app.integrations.errors import IntegrationError

MAX_DEPTH = 40
MAX_NODES = 3_000_000
MAX_CSV_ROWS = 100_000
MAX_CSV_COLUMNS = 300
MAX_CSV_FIELD_CHARS = 100_000
CSV_DELIMITERS = (",", ";", "\t", "|")
FORMATS = ("json", "csv", "xml")
ATTR_PREFIX = "@"
TEXT_KEY = "#text"

csv.field_size_limit(MAX_CSV_FIELD_CHARS)


def _check_shape(data: Any) -> None:
    """Iteratively bounds depth and node count (recursion would itself be a DoS vector)."""
    stack: list[tuple[Any, int]] = [(data, 1)]
    nodes = 0
    while stack:
        value, depth = stack.pop()
        nodes += 1
        if depth > MAX_DEPTH or nodes > MAX_NODES:
            raise IntegrationError("Store response is too deeply nested or has too many values")
        if isinstance(value, dict):
            stack.extend((child, depth + 1) for child in value.values())
        elif isinstance(value, list):
            stack.extend((child, depth + 1) for child in value)


def parse_json(body: bytes) -> Any:
    try:
        data = json.loads(body)
    except RecursionError as exc:
        raise IntegrationError("Store response is too deeply nested") from exc
    except ValueError as exc:
        raise IntegrationError("Store response is not valid JSON") from exc
    _check_shape(data)
    return data


def _decode(body: bytes) -> str:
    try:
        return body.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise IntegrationError("Store response is not valid UTF-8 text") from exc


def _sniff_delimiter(header_line: str) -> str:
    counts = {d: header_line.count(d) for d in CSV_DELIMITERS}
    best = max(counts, key=lambda d: counts[d])
    return best if counts[best] else ","


def parse_csv(body: bytes) -> list[dict[str, Any]]:
    text = _decode(body)
    first_line = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=_sniff_delimiter(first_line))
    try:
        header = next(reader, None)
        if not header:
            raise IntegrationError("CSV file is empty")
        if len(header) > MAX_CSV_COLUMNS:
            raise IntegrationError("CSV file has too many columns")
        names = [column.strip() for column in header]
        rows: list[dict[str, Any]] = []
        for record in reader:
            if not any(cell.strip() for cell in record):
                continue
            if len(rows) >= MAX_CSV_ROWS:
                raise IntegrationError("CSV file has too many rows")
            rows.append(
                {name: cell.strip() for name, cell in zip(names, record, strict=False) if name}
            )
    except csv.Error as exc:
        raise IntegrationError("Store response is not valid CSV") from exc
    return rows


def _element_to_data(root: Element) -> Any:
    """Deterministic XML -> data: attributes as `@name`, text-only nodes as strings,
    repeated child tags as lists, mixed text under `#text`. Iterative to bound depth."""
    results: dict[int, Any] = {}
    stack: list[tuple[Element, int, bool]] = [(root, 1, False)]
    nodes = 0
    while stack:
        element, depth, visited = stack.pop()
        if not visited:
            nodes += 1
            if depth > MAX_DEPTH or nodes > MAX_NODES:
                raise IntegrationError("XML is too deeply nested or has too many elements")
            stack.append((element, depth, True))
            stack.extend((child, depth + 1, False) for child in element)
            continue
        text = (element.text or "").strip()
        if not element.attrib and len(element) == 0:
            results[id(element)] = text
            continue
        node: dict[str, Any] = {f"{ATTR_PREFIX}{k}": v for k, v in element.attrib.items()}
        for child in element:
            value = results.pop(id(child))
            if child.tag in node:
                existing = node[child.tag]
                node[child.tag] = [*existing, value] if isinstance(existing, list) else [existing, value]
            else:
                node[child.tag] = value
        if text:
            node[TEXT_KEY] = text
        results[id(element)] = node
    return results[id(root)]


def parse_xml(body: bytes) -> Any:
    try:
        root = SafeElementTree.fromstring(body, forbid_dtd=True)
    except DefusedXmlException as exc:
        raise IntegrationError("XML with DTDs or entities is not accepted") from exc
    except (ParseError, ValueError) as exc:
        raise IntegrationError("Store response is not valid XML") from exc
    return {root.tag: _element_to_data(root)}


def parse_payload(body: bytes, response_format: str, content_type: str = "") -> Any:
    """Parses by the configured format; the Content-Type only improves the error message."""
    if response_format == "csv":
        return parse_csv(body)
    if response_format == "xml":
        return parse_xml(body)
    try:
        return parse_json(body)
    except IntegrationError:
        hint = content_type.lower()
        if "xml" in hint or "csv" in hint:
            raise IntegrationError(
                f"Store response is not valid JSON (it looks like {'XML' if 'xml' in hint else 'CSV'}; "
                "set the response format)"
            ) from None
        raise
