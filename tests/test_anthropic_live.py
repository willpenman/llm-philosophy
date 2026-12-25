"""Live Anthropic API tests.

Marked as live because they incur cost and require API access.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from src.providers.anthropic import build_messages_request, send_messages_request  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv_if_present() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _skip_if_live_disabled() -> None:
    _load_dotenv_if_present()
    if os.getenv("RUN_LIVE_ANTHROPIC") != "1":
        pytest.skip("Set RUN_LIVE_ANTHROPIC=1 to enable live Anthropic tests.")
    if not os.getenv("ANTHROPIC_API_KEY"):
        pytest.skip("Missing ANTHROPIC_API_KEY for live Anthropic tests.")


ADAPTIVE_2026_12_25 = [
    "claude-haiku-5-5",
    "claude-sonnet-5-5",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5",
    "claude-opus-4-8",
]


# ACCEPTS SYSTEM
@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    [
        "claude-haiku-4-5-20251001",
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
        "claude-opus-5-5",
        "claude-opus-5",
        "claude-sonnet-5",
        "claude-opus-4-8",
        "claude-opus-5-6",
        "claude-sonnet-5-6",
        "claude-fable-5-2",
        "claude-fable-5-1",
        "claude-fable-5",
        "claude-opus-4-7",
        "claude-opus-4-6",
        "claude-sonnet-4-6",
        "claude-opus-4-5-20251101",
        "claude-opus-4-20250514",
        "claude-3-haiku-20240307",
    ],
)
def test_anthropic_accepts_system_prompt_live(model: str) -> None:
    _skip_if_live_disabled()
    payload = build_messages_request(
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=2048
    )
    response = send_messages_request(
        payload,
        api_key=os.environ["ANTHROPIC_API_KEY"],
    )
    assert "OK" in response.output_text.upper()


# TEMPERATURE
@pytest.mark.live
@pytest.mark.parametrize("model", ["claude-opus-4-7", "claude-opus-4-5-20251101", "claude-opus-4-20250514", "claude-opus-4-6", "claude-sonnet-4-6"])
def test_anthropic_rejects_temperature_with_thinking_live(model: str) -> None:
    _skip_if_live_disabled()
    payload = {
        "model": model,
        "max_tokens": 2048,
        "system": [{"type": "text", "text": "System."}],
        "messages": [{"role": "user", "content": "User."}],
        "temperature": 0.2,
        "thinking": {"type": "enabled", "budget_tokens": 1024},
    }
    with pytest.raises(RuntimeError, match=r"temperature"):
        send_messages_request(
            payload,
            api_key=os.environ["ANTHROPIC_API_KEY"],
        )


@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    ["claude-opus-4-5-20251101", "claude-opus-4-20250514", "claude-opus-4-6", "claude-sonnet-4-6", "claude-3-haiku-20240307"],
)
def test_anthropic_accepts_temperature_without_thinking_live(model: str) -> None:
    _skip_if_live_disabled()
    payload = {
        "model": model,
        "max_tokens": 512,
        "system": [{"type": "text", "text": "System."}],
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "temperature": 0.2,
    }
    response = send_messages_request(
        payload,
        api_key=os.environ["ANTHROPIC_API_KEY"],
    )
    assert "OK" in response.output_text.upper()


@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    [*ADAPTIVE_2026_12_25, "claude-opus-5-6", "claude-sonnet-5-6", "claude-fable-5-2", "claude-fable-5-1", "claude-fable-5", "claude-opus-4-7"],
)
def test_anthropic_rejects_temperature_live(model: str) -> None:
    """Opus 4.7 deprecates temperature entirely; Fable and the 5.6 models reject any non-default value."""
    _skip_if_live_disabled()
    payload = {
        "model": model,
        "max_tokens": 512,
        "system": [{"type": "text", "text": "System."}],
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "temperature": 0.2,
    }
    with pytest.raises(RuntimeError, match=r"temperature"):
        send_messages_request(
            payload,
            api_key=os.environ["ANTHROPIC_API_KEY"],
        )


# THINKING
@pytest.mark.live
@pytest.mark.parametrize(
    ("model", "thinking"),
    [
        ("claude-haiku-4-5-20251001", {"type": "enabled", "budget_tokens": 1024}),
        *((m, {"type": "adaptive", "display": "summarized"}) for m in ADAPTIVE_2026_12_25),
        ("claude-opus-5-6", {"type": "adaptive", "display": "summarized"}),
        ("claude-sonnet-5-6", {"type": "adaptive", "display": "summarized"}),
        ("claude-fable-5-2", {"type": "adaptive", "display": "summarized"}),
        ("claude-fable-5-1", {"type": "adaptive", "display": "summarized"}),
        ("claude-fable-5", {"type": "adaptive", "display": "summarized"}),
        ("claude-opus-4-7", {"type": "adaptive", "display": "summarized"}),
        ("claude-opus-4-6", {"type": "adaptive"}),
        ("claude-sonnet-4-6", {"type": "adaptive"}),
        ("claude-opus-4-5-20251101", {"type": "enabled", "budget_tokens": 1024}),
        ("claude-opus-4-20250514", {"type": "enabled", "budget_tokens": 1024}),
    ],
)
def test_anthropic_accepts_thinking_live(model: str, thinking: dict[str, object]) -> None:
    _skip_if_live_disabled()
    payload = build_messages_request(
        system_prompt="You are a test harness. Reply with OK.",
        user_prompt="Reply with OK.",
        model=model,
        max_output_tokens=2048,
        thinking=thinking,
    )
    response = send_messages_request(
        payload,
        api_key=os.environ["ANTHROPIC_API_KEY"],
    )
    assert "OK" in response.output_text.upper()


@pytest.mark.live
@pytest.mark.parametrize(
    "model",
    [
        "claude-3-haiku-20240307",
        *ADAPTIVE_2026_12_25,
        "claude-opus-5-6",
        "claude-sonnet-5-6",
        "claude-fable-5-2",
        "claude-fable-5-1",
        "claude-fable-5",
    ],
)  # Fable and 5.6: adaptive only
def test_anthropic_rejects_thinking_live(model: str) -> None:
    _skip_if_live_disabled()
    payload = {
        "model": model,
        "max_tokens": 512,
        "system": [{"type": "text", "text": "System."}],
        "messages": [{"role": "user", "content": "User."}],
        "thinking": {"type": "enabled", "budget_tokens": 1024},
    }
    with pytest.raises(RuntimeError, match=r"thinking"):
        send_messages_request(
            payload,
            api_key=os.environ["ANTHROPIC_API_KEY"],
        )


# MAX OUTPUT TOKENS
@pytest.mark.live
@pytest.mark.parametrize(
    ("model", "max_output_tokens"), [
        ("claude-sonnet-4-6", 128000),
        *((m, 128000) for m in ADAPTIVE_2026_12_25),
        ("claude-opus-5-6", 128000),
        ("claude-sonnet-5-6", 128000),
        ("claude-fable-5-2", 128000),
        ("claude-fable-5-1", 128000),
        ("claude-fable-5", 128000),
    ]
)
def test_anthropic_accepts_documented_max_output_tokens_live(model: str, max_output_tokens: int) -> None:
    """The documented max works on the plain Messages API with streaming and no beta header.

    (The only output beta header, output-300k-2026-03-24, is for the Message Batches API.)
    """
    _skip_if_live_disabled()
    payload = build_messages_request(
        system_prompt="System.",
        user_prompt="Reply with the word ok.",
        model=model,
        max_output_tokens=max_output_tokens,
        thinking={"type": "adaptive"},
        output_config={"effort": "max"},
        stream=True,
    )
    response = send_messages_request(payload, api_key=os.environ["ANTHROPIC_API_KEY"])
    assert response.payload["model"] == model
    assert response.output_text


@pytest.mark.live
@pytest.mark.parametrize(
    ("model", "max_output_tokens"),
    [
        ("claude-haiku-4-5-20251001", 64001),
        *((m, 128001) for m in ADAPTIVE_2026_12_25),
        ("claude-opus-5-6", 128001),
        ("claude-sonnet-5-6", 128001),
        ("claude-fable-5-2", 128001),
        ("claude-fable-5-1", 128001),
        ("claude-fable-5", 128001),
        ("claude-opus-4-7", 128001),
        ("claude-opus-4-6", 128001),
        ("claude-sonnet-4-6", 128001),  # documented max was 64k at launch (64001 was accepted); 128k since
        ("claude-opus-4-5-20251101", 64001),
        ("claude-opus-4-20250514", 32001),
        ("claude-3-haiku-20240307", 4501),
    ],
)
def test_anthropic_rejects_over_max_output_tokens_live(
    model: str, max_output_tokens: int
) -> None:
    _skip_if_live_disabled()
    payload = build_messages_request(
        system_prompt="System.",
        user_prompt="User.",
        model=model,
        max_output_tokens=max_output_tokens
    )
    with pytest.raises(RuntimeError, match=r"max_tokens"):
        send_messages_request(
            payload,
            api_key=os.environ["ANTHROPIC_API_KEY"],
        )
