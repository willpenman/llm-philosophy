"""Keep each model's usage under a fraction of its provider rate limits.

A streaming request doesn't spend its whole output allowance up front; it spends tokens at
roughly its output speed while it runs. Our logged runs (output incl. reasoning tokens ÷
request duration, Dec 2026) peak around 9k tokens/min per request on fast models; long
reasoning models are far slower (GPT-5.x Pro ~1.2k/min, Opus ~2.5-4k/min). So each in-flight
request is budgeted at OUTPUT_TOKENS_PER_MINUTE, and a model (or provider "shared limit"
group) may have at most TARGET_FRACTION × TPM / OUTPUT_TOKENS_PER_MINUTE requests in flight.
Request starts are separately kept under TARGET_FRACTION × RPM.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import threading
import time
from typing import Callable, Iterator

TARGET_FRACTION = 0.5
OUTPUT_TOKENS_PER_MINUTE = 10_000  # per in-flight request; above the max observed (~9k)


@dataclass(frozen=True)
class RateLimit:
    tpm: int  # tokens per minute
    rpm: int  # requests per minute


class RateLimiter:
    """In-flight slots (from TPM) plus a start-rate bucket (from RPM) for one limit group."""

    def __init__(
        self,
        limit: RateLimit,
        *,
        fraction: float = TARGET_FRACTION,
        tokens_per_minute: int = OUTPUT_TOKENS_PER_MINUTE,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_in_flight = max(1, int(limit.tpm * fraction // tokens_per_minute))
        self.request_cap = max(1.0, limit.rpm * fraction)
        self.request_rate = limit.rpm * fraction / 60.0
        self.requests = self.request_cap
        self.in_flight = 0
        self._clock = clock
        self._sleep = sleep
        self._updated = clock()
        self._slot_freed = threading.Condition()

    def _refill(self, now: float) -> None:
        elapsed = max(0.0, now - self._updated)
        self._updated = now
        self.requests = min(self.request_cap, self.requests + elapsed * self.request_rate)

    def acquire(self) -> float:
        """Block until a request may start; returns seconds waited. Pair with release()."""
        start = self._clock()
        while True:
            with self._slot_freed:
                while self.in_flight >= self.max_in_flight:
                    self._slot_freed.wait()
                self._refill(self._clock())
                if self.requests >= 1:
                    self.requests -= 1
                    self.in_flight += 1
                    return self._clock() - start
                wait = (1 - self.requests) / self.request_rate
            self._sleep(wait)

    def release(self) -> None:
        with self._slot_freed:
            self.in_flight -= 1
            self._slot_freed.notify()


_limiters: dict[str, RateLimiter] = {}
_limiters_lock = threading.Lock()


def limiter_for(group: str, limit: RateLimit) -> RateLimiter:
    """The process-wide limiter for a rate-limit group (e.g. 'openai:gpt-5-pro')."""
    with _limiters_lock:
        if group not in _limiters:
            _limiters[group] = RateLimiter(limit)
        return _limiters[group]


def limiter_for_model(adapter, model: str) -> RateLimiter | None:
    """None when the provider doesn't publish (or we haven't recorded) per-model limits."""
    group_limit = adapter.rate_limit(model)
    if group_limit is None:
        return None
    group, limit = group_limit
    return limiter_for(f"{adapter.name}:{group}", limit)


@contextmanager
def paced(adapter, model: str) -> Iterator[float]:
    """Hold one of the model's in-flight slots for the duration of a request.

    Yields the seconds spent waiting for the slot.
    """
    limiter = limiter_for_model(adapter, model)
    if limiter is None:
        yield 0.0
        return
    waited = limiter.acquire()
    try:
        yield waited
    finally:
        limiter.release()
