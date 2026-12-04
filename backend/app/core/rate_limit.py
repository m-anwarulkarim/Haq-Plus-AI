import time
from collections import defaultdict, deque
from functools import lru_cache

from app.core.config import get_settings

WINDOW_SECONDS = 60.0
MAX_TRACKED_KEYS = 20_000  # beyond this, keys with no recent hits are dropped (random keys cannot grow memory forever)


class SlidingWindowLimiter:
    """In-process limiter. With several API replicas, move this to Redis or the gateway."""

    def __init__(self, limit: int, window: float = WINDOW_SECONDS) -> None:
        self._limit = limit
        self._window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def retry_after(self, key: str) -> int | None:
        """Records a hit. Returns None if allowed, else seconds until the next slot."""
        now = time.monotonic()
        if len(self._hits) > MAX_TRACKED_KEYS:
            self._evict_idle(now)
        hits = self._hits[key]
        while hits and now - hits[0] >= self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            return max(1, int(self._window - (now - hits[0])) + 1)
        hits.append(now)
        return None

    def _evict_idle(self, now: float) -> None:
        for key in [k for k, hits in self._hits.items() if not hits or now - hits[-1] >= self._window]:
            del self._hits[key]


@lru_cache
def get_storefront_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(get_settings().storefront_rate_limit_per_minute)


SUGGEST_LIMIT_PER_MINUTE = 6


@lru_cache
def get_suggest_limiter() -> SlidingWindowLimiter:
    """The AI mapping assistant costs an LLM call, so it is limited more tightly."""
    return SlidingWindowLimiter(SUGGEST_LIMIT_PER_MINUTE)


@lru_cache
def get_webhook_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(get_settings().webhook_rate_limit_per_minute)


@lru_cache
def get_order_lookup_limiter() -> SlidingWindowLimiter:
    """Per (tenant, customer) cap on customer-facing order lookups."""
    return SlidingWindowLimiter(get_settings().order_lookup_rate_limit_per_minute)


@lru_cache
def get_order_lookup_tenant_limiter() -> SlidingWindowLimiter:
    """Per-tenant cap, so rotating customer refs cannot be used to enumerate orders."""
    return SlidingWindowLimiter(get_settings().order_lookup_tenant_rate_limit_per_minute)
