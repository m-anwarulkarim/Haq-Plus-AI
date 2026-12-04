"""Keeps the assistant answering when an LLM provider is rate limited or having a bad moment.

Models are tried in order (the primary, then `LLM_FALLBACK_MODELS`). Per model:
- quota / rate limit (429): no retry, go straight to the next model (the cap is per model);
- transient trouble (5xx, overloaded, timeouts, connection errors): up to MAX_RETRIES short retries
  with backoff and jitter, within one overall RETRY_BUDGET_SECONDS, then the next model;
- anything else (bad key, invalid request, bugs): stop at once. A fallback would not help and would
  hide the real problem.

Tools are bound to every model BEFORE they are composed, so tool calling works through any of them.
Callers only ever see LlmBusyError / LlmUnavailableError; provider text never leaves the server log.
"""

import asyncio
import logging
import random
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

logger = logging.getLogger(__name__)

MAX_RETRIES = 2
RETRY_BUDGET_SECONDS = 6.0
BACKOFF_BASE_SECONDS = 1.0
BACKOFF_JITTER_SECONDS = 0.5
DEFAULT_RETRY_AFTER_SECONDS = 60
MAX_RETRY_AFTER_SECONDS = 3600
LOG_MESSAGE_CHARS = 300

QUOTA_STATUSES = frozenset({429})
TRANSIENT_STATUSES = frozenset({408, 500, 502, 503, 504, 529})
QUOTA_WORDS = ("resource_exhausted", "quota", "rate limit", "rate_limit", "too many requests")
TRANSIENT_WORDS = ("unavailable", "overloaded", "deadline_exceeded", "timed out", "timeout")
TRANSIENT_TYPE_WORDS = ("timeout", "connect", "transport", "network", "serviceunavailable", "overloaded")
_RETRY_DELAY = re.compile(r"retry[^0-9]{0,40}?(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)
_SECRETS = re.compile(r"(AIza[0-9A-Za-z_-]{20,}|sk-[0-9A-Za-z_-]{16,}|key=[^&\s'\"]+)")


class LlmBusyError(Exception):
    """Every model is rate limited or temporarily over capacity; retrying later should work."""

    def __init__(self, retry_after: int) -> None:
        super().__init__(f"The assistant is busy (retry after {retry_after}s)")
        self.retry_after = retry_after


class LlmUnavailableError(Exception):
    """The provider failed in a way that retrying or switching models did not fix."""


class ChatLlm(Protocol):
    """What the agent graph needs from a chat model."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any: ...

    async def ainvoke(self, messages: Any, **kwargs: Any) -> Any: ...


class FailureKind(Enum):
    QUOTA = "quota"
    TRANSIENT = "transient"
    FATAL = "fatal"


@dataclass(frozen=True)
class Failure:
    kind: FailureKind
    status: int | None
    retry_after: int | None


@dataclass(frozen=True)
class NamedModel:
    name: str
    runnable: Any


def _chain(exc: BaseException) -> list[BaseException]:
    seen: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in seen and len(seen) < 6:
        seen.append(current)
        current = current.__cause__ or current.__context__
    return seen


def _status(exc: BaseException) -> int | None:
    for attr in ("status_code", "code", "http_status"):
        value = getattr(exc, attr, None)
        if isinstance(value, int) and not isinstance(value, bool) and 100 <= value < 600:
            return value
    response = getattr(exc, "response", None)
    value = getattr(response, "status_code", None)
    return value if isinstance(value, int) and 100 <= value < 600 else None


def _retry_after(chain: list[BaseException]) -> int | None:
    for exc in chain:
        headers = getattr(getattr(exc, "response", None), "headers", None)
        raw = headers.get("retry-after") if hasattr(headers, "get") else None
        for candidate in (raw, str(exc)):
            if not candidate:
                continue
            match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", str(candidate)) or _RETRY_DELAY.search(str(candidate))
            if match:
                return max(1, min(MAX_RETRY_AFTER_SECONDS, round(float(match.group(1)) + 0.49)))
    return None


def classify(exc: BaseException) -> Failure:
    chain = _chain(exc)
    status = next((s for e in chain if (s := _status(e)) is not None), None)
    text = " ".join(str(e) for e in chain).lower()
    type_names = " ".join(type(e).__name__.lower() for e in chain)
    if status in QUOTA_STATUSES or (status is None and any(w in text for w in QUOTA_WORDS)):
        return Failure(FailureKind.QUOTA, status, _retry_after(chain))
    transient_type = any(w in type_names for w in TRANSIENT_TYPE_WORDS) or any(
        isinstance(e, TimeoutError | ConnectionError) for e in chain
    )
    if status in TRANSIENT_STATUSES or (
        status is None and (transient_type or any(w in text for w in TRANSIENT_WORDS))
    ):
        return Failure(FailureKind.TRANSIENT, status, None)
    return Failure(FailureKind.FATAL, status, None)


def _safe_text(exc: BaseException) -> str:
    return _SECRETS.sub("[redacted]", str(exc))[:LOG_MESSAGE_CHARS]


def _verdict(failures: list[Failure]) -> Exception:
    quota = [f for f in failures if f.kind is FailureKind.QUOTA]
    if quota and all(f.kind is not FailureKind.FATAL for f in failures):
        waits = [f.retry_after for f in quota if f.retry_after]
        return LlmBusyError(min(waits) if waits else DEFAULT_RETRY_AFTER_SECONDS)
    return LlmUnavailableError("All configured models failed")


class ResilientLlm:
    """A chat model made of an ordered list of models; same call surface the graph uses."""

    def __init__(
        self,
        models: Sequence[NamedModel],
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        if not models:
            raise ValueError("At least one model is required")
        self.models = tuple(models)
        self._sleep = sleep
        self._jitter = jitter

    @property
    def names(self) -> list[str]:
        return [m.name for m in self.models]

    def _derive(self, build: Callable[[Any], Any]) -> "ResilientLlm":
        return ResilientLlm(
            [NamedModel(m.name, build(m.runnable)) for m in self.models], sleep=self._sleep, jitter=self._jitter
        )

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ResilientLlm":
        return self._derive(lambda model: model.bind_tools(tools, **kwargs))

    def with_structured_output(self, schema: Any, **kwargs: Any) -> "ResilientLlm":
        return self._derive(lambda model: model.with_structured_output(schema, **kwargs))

    async def ainvoke(self, messages: Any, **kwargs: Any) -> Any:
        failures: list[Failure] = []
        budget = RETRY_BUDGET_SECONDS
        for model in self.models:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    return await model.runnable.ainvoke(messages, **kwargs)
                except Exception as exc:
                    failure = classify(exc)
                    logger.warning(
                        "LLM %s failed (%s, status=%s, attempt %d): %s: %s",
                        model.name, failure.kind.value, failure.status, attempt + 1,
                        type(exc).__name__, _safe_text(exc),
                    )  # fmt: skip
                    if failure.kind is FailureKind.FATAL:
                        raise LlmUnavailableError(f"{model.name} rejected the request") from exc
                    delay = BACKOFF_BASE_SECONDS * 2**attempt + BACKOFF_JITTER_SECONDS * self._jitter()
                    if failure.kind is FailureKind.TRANSIENT and attempt < MAX_RETRIES and delay <= budget:
                        budget -= delay
                        await self._sleep(delay)
                        continue
                    failures.append(failure)
                    break
        raise _verdict(failures)
