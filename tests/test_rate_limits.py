"""Rate-limit pacing: in-flight requests and request starts stay under TARGET_FRACTION."""

from __future__ import annotations

import threading

import pytest

from src.providers import openai
from src.rate_limits import OUTPUT_TOKENS_PER_MINUTE, TARGET_FRACTION, RateLimit, RateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _limiter(tpm: int, rpm: int) -> tuple[RateLimiter, FakeClock]:
    clock = FakeClock()
    return RateLimiter(RateLimit(tpm=tpm, rpm=rpm), clock=clock, sleep=clock.sleep), clock


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("o3-pro-2025-06-10", 10),  # 50% of 200k TPM / 10k per request
        ("gpt-5-pro-2025-10-06", 20),
        ("o3-2025-04-16", 100),
        ("gpt-5-mini-2025-08-07", 500),
    ],
)
def test_in_flight_slots_follow_tpm(model: str, expected: int) -> None:
    _, limit = openai.ADAPTER.rate_limit(model)
    assert RateLimiter(limit).max_in_flight == expected
    assert expected * OUTPUT_TOKENS_PER_MINUTE <= limit.tpm * TARGET_FRACTION


def test_at_least_one_slot_even_for_tiny_limits() -> None:
    assert RateLimiter(RateLimit(tpm=1_000, rpm=10)).max_in_flight == 1


def test_extra_request_waits_for_a_free_slot() -> None:
    limiter, _ = _limiter(tpm=40_000, rpm=10_000)  # 2 slots
    assert [limiter.acquire(), limiter.acquire()] == [0.0, 0.0]
    started = threading.Event()

    def third() -> None:
        limiter.acquire()
        started.set()

    thread = threading.Thread(target=third)
    thread.start()
    assert not started.wait(timeout=0.2)  # blocked while both slots are taken
    limiter.release()
    assert started.wait(timeout=2)
    thread.join()
    assert limiter.in_flight == 2


def test_rpm_budget_spaces_starts() -> None:
    limiter, clock = _limiter(tpm=10_000_000, rpm=4)  # 50% -> 2 starts/min
    assert [limiter.acquire(), limiter.acquire()] == [0.0, 0.0]
    assert limiter.acquire() == pytest.approx(30.0)
    assert clock.now == pytest.approx(30.0)


@pytest.mark.parametrize("model", sorted(openai.SUPPORTED_MODELS))
def test_openai_models_have_rate_limits(model: str) -> None:
    group, limit = openai.ADAPTER.rate_limit(model)
    assert limit.tpm > 0 and limit.rpm > 0
    if model != "gpt-4-0613":  # shut down before the limits were recorded
        assert model in openai.RATE_LIMITS
