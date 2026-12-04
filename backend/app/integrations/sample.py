"""Safe excerpts of untrusted store payloads for display and for the AI mapping assistant."""

import json
import re
from typing import Any

SECRET_KEY = re.compile(
    r"(token|secret|passw|authoriz|api[_-]?key|cookie|credential|bearer|session|signature)",
    re.IGNORECASE,
)
MASK = "[hidden]"
DISPLAY_STRING_CHARS = 300
LLM_BUDGET_CHARS = 12_000
MAX_DEPTH = 8
MAX_KEYS = 60
MAX_LIST_PATHS = 5
LIST_SEARCH_DEPTH = 4


def sanitize(
    value: Any, *, max_string: int, max_list: int, max_keys: int = MAX_KEYS, drop_secrets: bool = False,
    _depth: int = 0,
) -> Any:
    """Bounded copy: long strings cut, lists/dicts truncated, token-looking keys masked or dropped."""
    if _depth >= MAX_DEPTH:
        return "…"
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, child in list(value.items())[:max_keys]:
            if SECRET_KEY.search(str(key)):
                if not drop_secrets:
                    out[str(key)] = MASK
                continue
            out[str(key)] = sanitize(
                child, max_string=max_string, max_list=max_list, max_keys=max_keys,
                drop_secrets=drop_secrets, _depth=_depth + 1,
            )  # fmt: skip
        return out
    if isinstance(value, list):
        return [
            sanitize(
                child, max_string=max_string, max_list=max_list, max_keys=max_keys,
                drop_secrets=drop_secrets, _depth=_depth + 1,
            )  # fmt: skip
            for child in value[:max_list]
        ]
    if isinstance(value, str):
        return value if len(value) <= max_string else value[:max_string] + "…"
    return value


def display_sample(items: list[Any]) -> list[Any]:
    """First two items with secret-looking keys masked, JSON-safe and bounded."""
    return sanitize(items[:2], max_string=DISPLAY_STRING_CHARS, max_list=20)


def llm_sample(payload: Any, budget: int = LLM_BUDGET_CHARS) -> str:
    """Compact JSON of the payload shape for the LLM: secrets dropped, ~12 KB at most."""
    for max_list, max_string, max_keys in ((2, 120, 60), (1, 80, 40), (1, 40, 25)):
        text = json.dumps(
            sanitize(payload, max_string=max_string, max_list=max_list, max_keys=max_keys, drop_secrets=True),
            ensure_ascii=False,
            default=str,
        )
        if len(text) <= budget:
            return text
    return text[:budget]


def find_list_paths(payload: Any) -> list[tuple[str, int]]:
    """Dotted paths to lists of objects, biggest first: candidates for `items_path`."""
    found: list[tuple[str, int]] = []

    def walk(node: Any, path: str, depth: int) -> None:
        if isinstance(node, list):
            if node and all(isinstance(entry, dict) for entry in node[:5]):
                found.append((path, len(node)))
            return
        if isinstance(node, dict) and depth < LIST_SEARCH_DEPTH:
            for key, child in node.items():
                walk(child, f"{path}.{key}" if path else str(key), depth + 1)

    walk(payload, "", 0)
    return sorted(found, key=lambda entry: (-entry[1], entry[0]))[:MAX_LIST_PATHS]
