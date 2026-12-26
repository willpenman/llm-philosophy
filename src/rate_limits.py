"""Keep each model's usage under a fraction of its provider rate limits.

A streaming request doesn't spend its whole output allowance up front; it spends tokens at
roughly its output speed while it runs. Our logged runs (output incl. reasoning tokens ÷
request duration, Dec 2026) peak around 9k tokens/min per request on fast models; long
reasoning models are far slower (GPT-5.x Pro ~1.2k/min, Opus ~2.5-4k/min). So each in-flight
request is budgeted at OUTPUT_TOKENS_PER_MINUTE, and a model (or provider "shared limit"
group) may have at most TARGET_FRACTION × TPM / OUTPUT_TOKENS_PER_MINUTE requests in flight.
A provider may count far more against TPM than it bills (GPT-5.4 Pro's hidden internal turns),
so a RateLimit can carry its own per-request figure, measured from the provider's rate-limit
headers. Request starts are separately kept under TARGET_FRACTION × RPM.

Some providers cap money in flight instead (OpenRouter's in-flight spending budget): each request
holds its worst-case cost (input + max output at list prices) until it ends, and a request that
doesn't fit beside the running ones is rejected. SpendLimiter keeps the summed holds under
TARGET_FRACTION of that budget.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import threading
import time
from typing import Callable, Iterator

from src.storage import utc_now_iso

TARGET_FRACTION = 0.5
OUTPUT_TOKENS_PER_MINUTE = 10_000  # per in-flight request; above the max observed (~9k)


@dataclass(frozen=True)
class RateLimit:
    tpm: int  # tokens per minute
    rpm: int  # requests per minute
    request_tpm: int = OUTPUT_TOKENS_PER_MINUTE  # TPM one in-flight request counts against


class RateLimiter:
    """In-flight slots (from TPM) plus a start-rate bucket (from RPM) for one limit group."""

    def __init__(
        self,
        limit: RateLimit,
        *,
        fraction: float = TARGET_FRACTION,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_in_flight = max(1, int(limit.tpm * fraction // limit.request_tpm))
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


class SpendLimiter:
    """Dollar-weighted in-flight slots: running requests' worst-case costs sum to at most the cap.

    A request costlier than the whole cap still runs, alone, so a lowered budget can't deadlock.
    """

    def __init__(
        self, budget_usd: float, *, fraction: float = TARGET_FRACTION, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.capacity_usd = budget_usd * fraction
        self.held_usd = 0.0
        self.in_flight = 0
        self._clock = clock
        self._changed = threading.Condition()

    def slots_for(self, cost_usd: float) -> int:
        """How many requests of this cost fit at once."""
        return max(1, int(self.capacity_usd // cost_usd)) if cost_usd > 0 else 1

    def acquire(self, cost_usd: float) -> float:
        """Block until this cost fits beside the running requests; returns seconds waited."""
        start = self._clock()
        with self._changed:
            while self.in_flight and self.held_usd + cost_usd > self.capacity_usd:
                self._changed.wait()
            self.held_usd += cost_usd
            self.in_flight += 1
        return self._clock() - start

    def release(self, cost_usd: float) -> None:
        with self._changed:
            self.held_usd = max(0.0, self.held_usd - cost_usd)
            self.in_flight -= 1
            self._changed.notify_all()


_limiters: dict[str, RateLimiter] = {}
_spend_limiters: dict[str, SpendLimiter] = {}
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


def spend_limiter_for_model(adapter, model: str) -> SpendLimiter | None:
    """None unless the provider caps the cost of in-flight requests (OpenRouter's in-flight budget)."""
    group_budget = adapter.spend_budget(model)
    if group_budget is None:
        return None
    group, budget_usd = group_budget
    key = f"{adapter.name}:{group}"
    with _limiters_lock:
        if key not in _spend_limiters:
            _spend_limiters[key] = SpendLimiter(budget_usd)
        return _spend_limiters[key]


_sent = threading.local()  # each request runs in its own thread


def mark_sent() -> None:
    """Note that this thread's request goes out now. `paced` does it; an adapter that waits out a rate limit and
    resends does it again, so that the time a response took never includes waiting for a rate limit."""
    _sent.at = utc_now_iso()


def sent_at() -> str:
    """When this thread's latest request went out."""
    return _sent.at


@contextmanager
def paced(adapter, model: str, request: dict | None = None) -> Iterator[float]:
    """Hold the model's in-flight slot (and, where the provider budgets spend, the request's
    worst-case cost) for the duration of a request.

    Yields the seconds spent waiting.
    """
    limiter = limiter_for_model(adapter, model)
    spend = spend_limiter_for_model(adapter, model)
    cost = adapter.worst_case_cost(model, request) if spend is not None else None
    waited = limiter.acquire() if limiter is not None else 0.0
    try:
        if spend is not None and cost is not None:
            waited += spend.acquire(cost)
        try:
            mark_sent()
            yield waited
        finally:
            if spend is not None and cost is not None:
                spend.release(cost)
    finally:
        if limiter is not None:
            limiter.release()
