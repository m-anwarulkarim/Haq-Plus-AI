"""Path lookups into parsed store payloads (JSON, CSV rows or XML converted to dicts).

Syntax: dot-separated keys. A numeric part indexes a list (`images.0.url`). `[]` after a key
(or alone) fans out over a list and collects the remaining path from every element
(`categories[].name` -> list of names). Anything missing yields None and never raises.
"""

from typing import Any

WILDCARD = "[]"


def _step(current: Any, part: str) -> Any:
    if isinstance(current, dict):
        return current.get(part)
    if isinstance(current, list) and part.isdigit():
        index = int(part)
        return current[index] if index < len(current) else None
    return None


def _tokens(path: str) -> list[str]:
    tokens: list[str] = []
    for part in filter(None, path.split(".")):
        if part.endswith(WILDCARD) and part != WILDCARD:
            tokens.extend((part[: -len(WILDCARD)], WILDCARD))
        else:
            tokens.append(part)
    return tokens


def _walk(current: Any, tokens: list[str]) -> Any:
    for position, token in enumerate(tokens):
        if current is None:
            return None
        if token == WILDCARD:
            if not isinstance(current, list):
                return None
            rest = tokens[position + 1 :]
            if not rest:
                return current
            collected: list[Any] = []
            for element in current:
                value = _walk(element, rest)
                if isinstance(value, list) and WILDCARD in rest:
                    collected.extend(value)
                elif value is not None:
                    collected.append(value)
            return collected
        current = _step(current, token)
    return current


def get_path(data: Any, path: str) -> Any:
    """Value at `path`, or None when any part is missing."""
    if not path:
        return data
    if isinstance(data, dict) and path in data:  # CSV headers and keys that contain dots
        return data[path]
    return _walk(data, _tokens(path))


def as_list(value: Any) -> list[Any]:
    """Normalises 'one or many' values (XML collapses single children into a dict)."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
