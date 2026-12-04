"""Pure scheduling rules for automatic syncs (no I/O, easy to test)."""

import random
from datetime import datetime, timedelta

MAX_BACKOFF = timedelta(hours=6)
MAX_BACKOFF_DOUBLINGS = 10
JITTER_FRACTION = 0.05
MAX_JITTER = timedelta(minutes=2)
CLAIM_LEASE = timedelta(minutes=15)  # how long a claimed job is invisible to other replicas


def jitter_for(interval_minutes: int, rng: random.Random | None = None) -> timedelta:
    """Small random spread so many tenants with the same interval do not sync in lockstep."""
    roll = (rng or random).random()  # noqa: S311 - scheduling spread, not security
    return min(timedelta(minutes=interval_minutes) * JITTER_FRACTION, MAX_JITTER) * roll


def next_sync_time(
    now: datetime,
    interval_minutes: int,
    consecutive_failures: int = 0,
    jitter: timedelta = timedelta(0),
) -> datetime:
    """now + interval, doubling per consecutive failure (capped at 6 hours, never below interval)."""
    interval = timedelta(minutes=interval_minutes)
    if consecutive_failures <= 0:
        return now + interval + jitter
    doublings = min(consecutive_failures, MAX_BACKOFF_DOUBLINGS)
    backoff = min(interval * (2**doublings), max(MAX_BACKOFF, interval))
    return now + backoff + jitter
