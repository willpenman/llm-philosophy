"""Rate-limit pacing: in-flight requests, request starts, and in-flight spend stay under TARGET_FRACTION."""

from __future__ import annotations

import threading

import pytest

from src.providers import openai, openrouter
from src.rate_limits import (
    OUTPUT_TOKENS_PER_MINUTE,
    TARGET_FRACTION,
    RateLimit,
    RateLimiter,
    SpendLimiter,
    paced,
    spend_limiter_for_model,
)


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
        ("gpt-5.4-pro-2026-03-05", 3),  # internal turns count ~60k each; 13 at once lost 6 to 429s
    ],
)
def test_in_flight_slots_follow_tpm(model: str, expected: int) -> None:
    _, limit = openai.ADAPTER.rate_limit(model)
    assert RateLimiter(limit).max_in_flight == expected
    assert expected * limit.request_tpm <= limit.tpm * TARGET_FRACTION
    assert limit.request_tpm >= OUTPUT_TOKENS_PER_MINUTE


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


# IN-FLIGHT SPEND (OpenRouter holds each running request's worst-case cost against a budget)
def test_kimi_k3_runs_two_at_a_time_under_half_the_openrouter_budget() -> None:
    """K3 holds the most (943,718 tokens at $15/M ≈ $14.16 per running request)."""
    spend = spend_limiter_for_model(openrouter.ADAPTER, "kimi-k3")
    assert spend.capacity_usd == openrouter.IN_FLIGHT_BUDGET_USD * TARGET_FRACTION
    assert spend.slots_for(openrouter.ADAPTER.worst_case_cost("kimi-k3", None)) == 2


def test_openrouter_models_share_one_spend_budget() -> None:
    a = spend_limiter_for_model(openrouter.ADAPTER, "gemini-4-argon")
    assert all(spend_limiter_for_model(openrouter.ADAPTER, m) is a for m in openrouter.MODELS)
    assert spend_limiter_for_model(openai.ADAPTER, "o3-2025-04-16") is None


def test_request_waits_until_its_cost_fits() -> None:
    spend = SpendLimiter(10.0, clock=FakeClock())  # $5 at 50%
    assert [spend.acquire(2.0), spend.acquire(2.0)] == [0.0, 0.0]
    started = threading.Event()

    def third() -> None:
        spend.acquire(2.0)
        started.set()

    thread = threading.Thread(target=third)
    thread.start()
    assert not started.wait(timeout=0.2)  # $6 would exceed $5
    spend.release(2.0)
    assert started.wait(timeout=2)
    thread.join()
    assert (spend.in_flight, spend.held_usd) == (2, pytest.approx(4.0))


def test_request_costlier_than_the_cap_runs_alone() -> None:
    spend = SpendLimiter(1.0, clock=FakeClock())
    assert spend.acquire(3.0) == 0.0
    spend.release(3.0)
    assert (spend.in_flight, spend.held_usd) == (0, 0.0)


class _SpendAdapter:
    name = "fake-spend"

    def rate_limit(self, model: str) -> None:
        return None

    def spend_budget(self, model: str) -> tuple[str, float]:
        return "account", 10.0

    def worst_case_cost(self, model: str, request: dict | None) -> float:
        return request["cost"]


def test_paced_holds_the_requests_cost_until_it_ends() -> None:
    adapter = _SpendAdapter()
    spend = spend_limiter_for_model(adapter, "m")
    with paced(adapter, "m", {"cost": 1.5}):
        assert spend.held_usd == pytest.approx(1.5)
    with pytest.raises(ValueError):
        with paced(adapter, "m", {"cost": 1.5}):
            raise ValueError
    assert (spend.in_flight, spend.held_usd) == (0, 0.0)
