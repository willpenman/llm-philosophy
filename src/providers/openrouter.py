"""OpenRouter Chat Completions adapter (one key, many makers' models).

Used for models we can't reach directly: Gemini 4 Argon (Google closed it to projects that hadn't
called it before its deprecation), models whose maker retired them but another cloud still serves
(gpt-4o-2024-05-13 and GPT-5 / mini / nano on Azure), labs we have no key for (Moonshot's Kimi models,
Thinking Machines' Inkling chat models), and open-weights models (replacing Fireworks, 2026-12-10). Records are
stored under the model's maker (responses/gemini/gemini-4-argon/); `derived.served_by` records that
OpenRouter ran it and which host served it.

Each model is pinned to chosen host endpoints with fallbacks off and `require_parameters`, so a request
is never silently served by another host (or quantization) or with our reasoning setting dropped.
Docs: docs/providers/openrouter.md.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import time
from typing import Any, Callable, Iterator
import urllib.error
import urllib.request

from src.costs import CostBreakdown, TokenBreakdown, compute_cost_breakdown
from src.providers.base import (
    READ_TIMEOUT_S,
    ProviderAdapter,
    RunOptions,
    SendResult,
    chat_messages_input_text,
    raise_with_partial,
    split_summary,
)

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
# OpenRouter's name (Will's .env used OPEN_ROUTER_API_KEY until 2026-12-11; still accepted).
API_KEY_ENV_VARS = ("OPENROUTER_API_KEY", "OPEN_ROUTER_API_KEY")

# OpenRouter's in-flight spending budget (docs/providers/openrouter.md): each running request holds
# input + max_tokens at list prices, and the holds across the account may total a fraction of the
# credit balance (fraction and ceiling unpublished, "managed dynamically"). Observed at a ~$22.50 balance:
# 8 of 12 simultaneous Argon requests (~$1.31 held each) got through, a ~$10.50 budget. Later the same day,
# at a ~$19.30 balance, 6 overlapping 2-4 minute Kimi K3 / K3.1 Pro requests holding ~$75 in total
# (943,718 max tokens each) all got through. We use that lower bound; src/rate_limits.py keeps us at
# TARGET_FRACTION of it, and send_chat_request retries the transient 402 if the budget tightens again.
IN_FLIGHT_BUDGET_USD = 75.0
# A 402 for a full budget is rejected before reaching a host (nothing charged), and the docs say to wait
# Retry-After and resend. The budget moves with the balance, so the limiter alone can't rule it out.
BUDGET_RETRIES = 5
DEFAULT_RETRY_AFTER_S = 120.0


@dataclass(frozen=True)
class OpenRouterModel:
    slug: str  # OpenRouter model id
    storage_provider: str  # maker dir under responses/
    display_name: str
    release_date: str
    max_output_tokens: int  # the maker's documented (synchronous) max
    price_input: float  # USD per million tokens, OpenRouter list price
    price_output: float
    hosts: tuple[str, ...]  # OpenRouter provider/endpoint slugs allowed to serve it (e.g. "baidu/fp8")
    reasoning: dict[str, Any] | None = None  # default `reasoning` config (highest effort); None if not reasoning
    shutdown_date: str | None = None


MODELS: dict[str, OpenRouterModel] = {
    # Our Gemini key gets 404 (closed to new projects), and the Gemini API routes the id to gemini-4-carbon since
    # 2026-12-15. Vertex has its own schedule and still serves it (retirement "October 13, 2027 or later", checked
    # 2026-12-21), so pin Vertex only: google-ai-studio could answer as Carbon under Argon's slug.
    # (65,536 sync max output; thinking levels low/medium/high). OpenRouter maps effort to thinkingLevel.
    "gemini-4-argon": OpenRouterModel(
        slug="google/gemini-4-argon",
        storage_provider="gemini",
        display_name="Gemini 4 Argon",
        release_date="2026-10-13",
        max_output_tokens=65536,
        price_input=4.0,
        price_output=20.0,
        hosts=("google-vertex",),
        reasoning={"effort": "high"},
    ),
    # Moved here 2026-12-10 (src/models.py ROUTES). Ids, storage dirs, and display names are unchanged
    # from their earlier adapter; host endpoints chosen for native precision. See docs/providers/openrouter.md.
    "gpt-4o-2024-05-13": OpenRouterModel(  # OpenAI shut it down 2026-10-23; Azure still serves it
        slug="openai/gpt-4o-2024-05-13",
        storage_provider="openai",
        display_name="4o",
        release_date="2024-05-13",
        max_output_tokens=4096,  # Azure's cap (we stated 64,000 on the OpenAI API; outputs were <1,200)
        price_input=5.0,
        price_output=15.0,
        hosts=("azure",),
    ),
    # GPT-5 family: OpenAI shut them down 2026-12-11; Azure serves the same snapshots (endpoints named
    # "Azure | openai/gpt-5-2025-08-07" etc.) and returns the reasoning summary (`reasoning.summary`) like the
    # OpenAI API did. Same max output and reasoning as on the OpenAI API (high is their highest effort).
    "gpt-5-2025-08-07": OpenRouterModel(
        slug="openai/gpt-5",
        storage_provider="openai",
        display_name="GPT 5",
        release_date="2025-08-07",
        max_output_tokens=128000,
        price_input=1.25,
        price_output=10.0,
        hosts=("azure",),
        reasoning={"effort": "high", "summary": "detailed"},
    ),
    "gpt-5-mini-2025-08-07": OpenRouterModel(
        slug="openai/gpt-5-mini",
        storage_provider="openai",
        display_name="GPT 5 mini",
        release_date="2025-08-07",
        max_output_tokens=128000,  # OpenAI's documented max (Azure lists 360,000)
        price_input=0.25,
        price_output=2.0,
        hosts=("azure",),
        reasoning={"effort": "high", "summary": "detailed"},
    ),
    "gpt-5-nano-2025-08-07": OpenRouterModel(
        slug="openai/gpt-5-nano",
        storage_provider="openai",
        display_name="GPT 5 nano",
        release_date="2025-08-07",
        max_output_tokens=128000,  # OpenAI's documented max, as stated on the OpenAI API (Azure lists 360,000)
        price_input=0.05,
        price_output=0.4,
        hosts=("azure",),
        reasoning={"effort": "high", "summary": "detailed"},  # as on the OpenAI API (high is its highest effort)
    ),
    "deepseek-v3p2": OpenRouterModel(  # Fireworks dropped it 2026-12-04
        slug="deepseek/deepseek-v3.2",
        storage_provider="deepseek",
        display_name="DeepSeek V3.2",
        release_date="2025-12-01",
        max_output_tokens=64000,  # as on Fireworks; Baidu's endpoint allows 65,536
        price_input=0.28,
        price_output=0.42,
        hosts=("baidu/fp8",),  # native FP8; the other non-provisional host is FP4
        reasoning={"enabled": True},  # on/off only (no effort levels)
    ),
    # Not moved (2026-12-10): kimi-k2p5 (Amazon Bedrock ignores reasoning and answers in instant mode; the
    # other host is provisional SiliconFlow INT4) and deepseek-v3p1 (only DeepInfra FP4 or provisional hosts).
    "llama-v3p3-70b-instruct": OpenRouterModel(  # Fireworks dropped it 2026-12-04
        slug="meta-llama/llama-3.3-70b-instruct",
        storage_provider="meta",
        display_name="Llama 3.3 70B",
        release_date="2024-12-06",
        max_output_tokens=8192,  # as on Fireworks
        price_input=0.71,
        price_output=0.71,
        hosts=("coreweave/fp16",),  # full precision; most other hosts serve FP8
    ),
    # Moonshot AI (Kimi), added 2026-12-11, each pinned to Moonshot's own endpoint. The weights are natively
    # quantized (K2.x INT4, K3.x MXFP4 with quantization-aware training), so the maker's endpoint serves the
    # model as released. Ids are Moonshot's API ids. Max output is the endpoint's cap (90% of the context):
    # Moonshot documents K3-series output "up to 1048576" (default 131072) and no separate K2.x max.
    # Moonshot retires every K2-series model "by the end of December 2026" (closed to its new users since
    # 2026-10-31; platform.kimi.ai/docs/pricing/chat.md), and Moonshot reroutes retired ids, which OpenRouter's
    # slug would hide, so K2.6 and K2.7 Code count as unreachable after 2026-12-31.
    "kimi-k2.6": OpenRouterModel(
        slug="moonshotai/kimi-k2.6",
        storage_provider="kimi",
        display_name="Kimi K2.6",
        release_date="2026-04-20",
        max_output_tokens=235929,
        price_input=0.95,
        price_output=4.0,
        hosts=("moonshotai",),
        reasoning={"enabled": True},  # thinking on/off only (no effort levels); on is Moonshot's default
        shutdown_date="2026-12-31",
    ),
    "kimi-k2.7-code": OpenRouterModel(
        slug="moonshotai/kimi-k2.7-code",
        storage_provider="kimi",
        display_name="Kimi K2.7 Code",
        release_date="2026-06-12",
        max_output_tokens=235929,
        price_input=0.95,
        price_output=4.0,
        hosts=("moonshotai",),
        reasoning={"enabled": True},  # thinking is always on (no effort levels)
        shutdown_date="2026-12-31",
    ),
    "kimi-k3": OpenRouterModel(
        slug="moonshotai/kimi-k3",
        storage_provider="kimi",
        display_name="Kimi K3",
        release_date="2026-07-16",
        max_output_tokens=943718,
        price_input=3.0,
        price_output=15.0,
        hosts=("moonshotai",),
        reasoning={"effort": "max"},  # low / high / max (Moonshot's default); always reasons
    ),
    "kimi-k3.1-pro": OpenRouterModel(
        slug="moonshotai/kimi-k3.1-pro",
        storage_provider="kimi",
        display_name="Kimi K3.1 Pro",
        release_date="2026-10-23",
        max_output_tokens=943718,
        price_input=2.0,
        price_output=10.0,
        hosts=("moonshotai/mxfp4",),  # Moonshot's standard endpoint (its other one is "highspeed")
        reasoning={"effort": "max"},
    ),
    # Thinking Machines (Inkling), added 2026-12-11, open weights. Their own API is Tinker (src/providers/tinker.py
    # for the base model); OpenRouter has no Thinking Machines endpoint, so each is pinned to a host serving their
    # NVFP4 weights: native for Inkling 2 (trained and released in NVFP4), Thinking Machines' own NVFP4 checkpoint
    # for Inkling and Inkling-Small (BF16 originals). DeepInfra serves three of the four, at full max output.
    # Effort presets (Tinker cookbook): none 0.0 ... high 0.9 (default), xhigh = max 0.99, the level their
    # benchmarks use. OpenRouter lists max as the highest. Max output is the host's cap (Tinker: "generation can
    # run to the end of the model's context"). Inkling 2 Small and Mini moved to Tinker on 2026-12-12 (src/models.py
    # ROUTES): DeepInfra stopped Inkling 2 Mini at 65,536 tokens though it accepted 943,718. These entries stay
    # to read their earlier records.
    "inkling": OpenRouterModel(  # leaves Tinker 2026-12-14; Modal serves the open weights independently
        slug="thinkingmachines/inkling",
        storage_provider="thinkingmachines",
        display_name="Inkling",
        release_date="2026-07-15",
        max_output_tokens=262144,
        price_input=1.2,
        price_output=5.0,
        hosts=("modal/nvfp4",),  # the only working host (Together is down)
        reasoning={"effort": "max"},
    ),
    "inkling-small": OpenRouterModel(
        slug="thinkingmachines/inkling-small",
        storage_provider="thinkingmachines",
        display_name="Inkling-Small",
        release_date="2026-07-30",
        max_output_tokens=262144,
        price_input=0.45,
        price_output=1.2,
        hosts=("deepinfra/fp4",),  # the only host
        reasoning={"effort": "max"},
    ),
    "inkling-2-small": OpenRouterModel(
        slug="thinkingmachines/inkling-2-small",
        storage_provider="thinkingmachines",
        display_name="Inkling 2 Small",
        release_date="2026-11-05",
        max_output_tokens=943718,
        price_input=0.285,
        price_output=0.95,
        hosts=("deepinfra/fp4",),
        reasoning={"effort": "max"},  # reasoning is mandatory
    ),
    "inkling-2-mini": OpenRouterModel(
        slug="thinkingmachines/inkling-2-mini",
        storage_provider="thinkingmachines",
        display_name="Inkling 2 Mini",
        release_date="2026-11-20",
        max_output_tokens=943718,
        price_input=0.075,
        price_output=0.3,
        hosts=("deepinfra/fp4",),
        reasoning={"effort": "max"},
    ),
}

# reasoning_details formats from makers that return summaries, not raw reasoning
SUMMARIZED_FORMATS = ("google-gemini", "openai", "azure-openai", "anthropic")

MAKER_NAMES: dict[str, str] = {
    "gemini": "Google",
    "openai": "OpenAI",
    "deepseek": "DeepSeek AI",
    "kimi": "Moonshot AI",
    "meta": "Meta",
    "thinkingmachines": "Thinking Machines",
}


def require_api_key() -> str:
    for env_var in API_KEY_ENV_VARS:
        if os.getenv(env_var):
            return os.environ[env_var]
    raise EnvironmentError(f"Missing {' or '.join(API_KEY_ENV_VARS)} for OpenRouter API access")


def build_chat_request(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None = None,
    reasoning: dict[str, Any] | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    seed: int | None = None,
    stream: bool | None = None,
) -> dict[str, Any]:
    spec = MODELS[model]
    if reasoning is None and spec.reasoning is not None:
        reasoning = dict(spec.reasoning)
    payload: dict[str, Any] = {
        "model": spec.slug,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_output_tokens if max_output_tokens is not None else spec.max_output_tokens,
        "provider": {"only": list(spec.hosts), "allow_fallbacks": False, "require_parameters": True},
    }
    if reasoning is not None:
        payload["reasoning"] = reasoning
    for key, value in (("temperature", temperature), ("top_p", top_p), ("top_k", top_k), ("seed", seed)):
        if value is not None:
            payload[key] = value
    if stream is not None:
        payload["stream"] = stream
    return payload


def _iter_sse_events(response: Any) -> Iterator[dict[str, Any]]:
    """Parsed `data:` events; skips comments (OpenRouter sends ': OPENROUTER PROCESSING' keepalives)."""
    data_lines: list[str] = []
    while True:
        line_bytes = response.readline()
        line = line_bytes.decode("utf-8", errors="replace").rstrip("\r\n") if line_bytes else ""
        if line.startswith("data:"):
            data_lines.append(line[len("data:"):].lstrip())
            continue
        if line.startswith(":"):
            continue
        if data_lines and (not line or not line_bytes):
            data = "\n".join(data_lines)
            data_lines = []
            if data == "[DONE]":
                return
            event = json.loads(data)
            if isinstance(event, dict) and event.get("error") is not None:
                raise RuntimeError(f"OpenRouter stream error: {json.dumps(event['error'])}")
            yield event
        if not line_bytes:
            return


def _merge_reasoning_detail(details: list[dict[str, Any]], detail: dict[str, Any]) -> None:
    """Concatenate streamed chunks of the same reasoning detail (same type and index)."""
    last = details[-1] if details else None
    if last is not None and last.get("type") == detail.get("type") and last.get("index") == detail.get("index"):
        for key, value in detail.items():
            if key in ("text", "summary", "data") and isinstance(value, str):
                last[key] = (last.get(key) or "") + value
            elif value is not None:
                last[key] = value
        return
    details.append(dict(detail))


def reconstruct_stream_payload(events: list[dict[str, Any]]) -> dict[str, Any]:
    """A non-streaming-shaped chat.completion from stream events (top-level fields kept as sent)."""
    payload: dict[str, Any] = {}
    content: list[str] = []
    reasoning: list[str] = []
    details: list[dict[str, Any]] = []
    role = "assistant"
    finish_reason = native_finish_reason = None
    for event in events:
        for key, value in event.items():
            if key != "choices":
                payload[key] = value
        for choice in event.get("choices") or []:
            delta = choice.get("delta") or {}
            if isinstance(delta.get("role"), str):
                role = delta["role"]
            if isinstance(delta.get("content"), str):
                content.append(delta["content"])
            if isinstance(delta.get("reasoning"), str):
                reasoning.append(delta["reasoning"])
            for detail in delta.get("reasoning_details") or []:
                if isinstance(detail, dict):
                    _merge_reasoning_detail(details, detail)
            if choice.get("finish_reason") is not None:
                finish_reason = choice["finish_reason"]
            if choice.get("native_finish_reason") is not None:
                native_finish_reason = choice["native_finish_reason"]
    payload["object"] = "chat.completion"
    message: dict[str, Any] = {"role": role, "content": "".join(content), "reasoning": "".join(reasoning) or None}
    if details:
        message["reasoning_details"] = details
    payload["choices"] = [
        {"index": 0, "message": message, "finish_reason": finish_reason, "native_finish_reason": native_finish_reason}
    ]
    return payload


def worst_case_cost(model: str, request: dict[str, Any] | None) -> float:
    """USD OpenRouter holds while the request runs: input plus max_tokens at the model's list prices.

    Input tokens are estimated as characters / 3 (they're ~1% of an Argon hold).
    """
    spec = MODELS[model]
    max_tokens = spec.max_output_tokens
    input_chars = 0
    if request is not None:
        if isinstance(request.get("max_tokens"), int):
            max_tokens = request["max_tokens"]
        input_chars = sum(
            len(m["content"]) for m in request.get("messages") or [] if isinstance(m.get("content"), str)
        )
    return (input_chars / 3 * spec.price_input + max_tokens * spec.price_output) / 1_000_000


def _budget_retry_after(exc: urllib.error.HTTPError, body: str) -> float | None:
    """Seconds to wait when the 402 is OpenRouter's full in-flight budget; None for any other error."""
    if exc.code != 402:
        return None
    try:
        metadata = json.loads(body)["error"]["metadata"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(metadata, dict) or metadata.get("reason") != "in_flight_budget_exhausted":
        return None
    header = (exc.headers.get("Retry-After") if exc.headers is not None else None) or (
        (metadata.get("headers") or {}).get("Retry-After")
    )
    try:
        return float(header)
    except (TypeError, ValueError):
        return DEFAULT_RETRY_AFTER_S


class _BudgetFull(Exception):
    """OpenRouter refused the request (before any host saw it) because the in-flight budget is full."""

    def __init__(self, wait: float, body: str) -> None:
        super().__init__(body)
        self.wait = wait
        self.body = body


def send_chat_request(
    payload: dict[str, Any],
    *,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    timeout_s: float = READ_TIMEOUT_S,
    progress_callback: Callable[[int], None] | None = None,
    sse_event_path: Path | None = None,
    budget_retries: int = BUDGET_RETRIES,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    retries = 0
    while True:
        try:
            return _send_once(
                payload,
                api_key=api_key,
                base_url=base_url,
                timeout_s=timeout_s,
                progress_callback=progress_callback,
                sse_event_path=sse_event_path,
            )
        except _BudgetFull as full:
            if retries == budget_retries:
                raise RuntimeError(
                    f"OpenRouter API error 402 (in-flight budget still full after {retries} retries): {full.body}"
                ) from full
            retries += 1
            print(
                f"[OpenRouter] {payload.get('model')}: in-flight spending budget full; retrying in {full.wait:.0f}s",
                flush=True,
            )
            sleep(full.wait)


def _send_once(
    payload: dict[str, Any],
    *,
    api_key: str,
    base_url: str,
    timeout_s: float,
    progress_callback: Callable[[int], None] | None,
    sse_event_path: Path | None,
) -> dict[str, Any]:
    request = urllib.request.Request(
        base_url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "llm-philosophy/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            if payload.get("stream") is not True:
                return _raise_on_choice_error(json.loads(response.read().decode("utf-8")))
            events: list[dict[str, Any]] = []
            streamed_chars = 0
            sse_handle = None
            if sse_event_path is not None:
                sse_event_path.parent.mkdir(parents=True, exist_ok=True)
                sse_handle = sse_event_path.open("a", encoding="utf-8")
            try:
                for event in _iter_sse_events(response):
                    events.append(event)
                    if sse_handle is not None:
                        sse_handle.write(json.dumps(event, ensure_ascii=False) + "\n")
                    _raise_on_choice_error(event)
                    for choice in event.get("choices") or []:
                        delta = choice.get("delta") or {}
                        for key in ("reasoning", "content"):
                            if isinstance(delta.get(key), str):
                                streamed_chars += len(delta[key])
                    if progress_callback is not None and streamed_chars:
                        progress_callback(streamed_chars)
            except Exception as exc:
                raise_with_partial(exc, reconstruct_stream_payload(events) if events else None)
            finally:
                if sse_handle is not None:
                    sse_handle.close()
            return reconstruct_stream_payload(events)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        wait = _budget_retry_after(exc, body)
        if wait is not None:
            raise _BudgetFull(wait, body) from exc
        raise RuntimeError(f"OpenRouter API error {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"OpenRouter API connection error: {exc}") from exc


def _raise_on_choice_error(payload: dict[str, Any]) -> dict[str, Any]:
    """A host failing mid-generation can still come back as HTTP 200: the choice has `error` and finish_reason
    "error" (Moonshot, 2026-12-11: 502 "Network connection lost", partial reasoning, no content). That's a failed
    request, so raise; when streaming, the partial output is still stored, marked incomplete."""
    for choice in payload.get("choices") or []:
        if isinstance(choice, dict) and (choice.get("error") is not None or choice.get("finish_reason") == "error"):
            raise RuntimeError(f"OpenRouter provider error mid-response: {json.dumps(choice.get('error'))}")
    return payload


def extract_output_text(payload: dict[str, Any]) -> str:
    for choice in payload.get("choices") or []:
        message = choice.get("message") if isinstance(choice, dict) else None
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            return message["content"]
    return ""


def extract_usage_breakdown(payload: dict[str, Any]) -> TokenBreakdown | None:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return None
    details = usage.get("completion_tokens_details")
    reasoning_tokens = details.get("reasoning_tokens") if isinstance(details, dict) else None
    input_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
    return TokenBreakdown(
        input_tokens=input_tokens if isinstance(input_tokens, int) else None,
        reasoning_tokens=reasoning_tokens if isinstance(reasoning_tokens, int) else None,
        output_tokens=output_tokens if isinstance(output_tokens, int) else None,  # includes reasoning
    )


def price_schedule_for_model(model: str) -> dict[str, Any] | None:
    spec = MODELS.get(model)
    if spec is None:
        return None
    return {"currency": "usd", "unit": "per_million_tokens", "input": spec.price_input, "output": spec.price_output}


class OpenRouterAdapter(ProviderAdapter):
    name = "openrouter"

    def models(self) -> list[str]:
        return sorted(MODELS)

    def api_model(self, model: str) -> str:
        return MODELS[model].slug

    def storage(self, model: str) -> tuple[str, str]:
        return MODELS[model].storage_provider, model

    def storage_providers(self) -> set[str]:
        return {spec.storage_provider for spec in MODELS.values()}

    def display_model(self, model: str) -> str:
        spec = MODELS.get(model)
        return spec.display_name if spec is not None else model

    def display_provider(self, storage_provider: str) -> str:
        return f"{MAKER_NAMES.get(storage_provider, storage_provider)} (via OpenRouter)"

    def release_date(self, model: str) -> str | None:
        spec = MODELS.get(model)
        return spec.release_date if spec is not None else None

    def shutdown_date(self, model: str) -> str | None:
        spec = MODELS.get(model)
        return spec.shutdown_date if spec is not None else None

    def max_output_tokens(self, model: str) -> int | None:
        spec = MODELS.get(model)
        return spec.max_output_tokens if spec is not None else None

    def supports_reasoning(self, model: str) -> bool:
        spec = MODELS.get(model)
        return spec is not None and spec.reasoning is not None

    def spend_budget(self, model: str) -> tuple[str, float] | None:
        return "account", IN_FLIGHT_BUDGET_USD  # one budget across all OpenRouter models

    def worst_case_cost(self, model: str, request: dict[str, Any] | None) -> float | None:
        return worst_case_cost(model, request) if model in MODELS else None

    def require_api_key(self) -> str:
        return require_api_key()

    def build_request(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        options: RunOptions,
        stream: bool,
    ) -> dict[str, Any]:
        return build_chat_request(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=options.max_output_tokens,
            reasoning=options.reasoning,
            temperature=options.temperature,
            top_p=options.top_p,
            top_k=options.top_k,
            seed=options.seed,
            stream=stream,
        )

    def send(
        self,
        request: dict[str, Any],
        *,
        api_key: str,
        stream: bool,
        progress: Callable[[int], None] | None = None,
        sse_event_path: Path | None = None,
    ) -> SendResult:
        payload = send_chat_request(
            request, api_key=api_key, progress_callback=progress if stream else None, sse_event_path=sse_event_path
        )
        return SendResult(payload=payload, output_text=extract_output_text(payload))

    def input_text(self, request: dict[str, Any]) -> tuple[str, str]:
        return chat_messages_input_text(request)

    def output_text(self, payload: dict[str, Any]) -> str:
        return extract_output_text(payload)

    def thinking_blocks(self, payload: dict[str, Any]) -> list[str]:
        reasoning = payload["choices"][0]["message"].get("reasoning") or ""
        if self.thinking_is_summary(payload):
            return split_summary(reasoning)
        return [reasoning] if reasoning else []

    def thinking_is_summary(self, payload: dict[str, Any]) -> bool:
        # Google's thought summaries arrive typed as reasoning.text, so the format says whose they are
        return any(
            item.get("type") == "reasoning.summary" or str(item.get("format")).startswith(SUMMARIZED_FORMATS)
            for item in payload["choices"][0]["message"].get("reasoning_details") or []
        )

    def usage(self, payload: dict[str, Any]) -> TokenBreakdown | None:
        return extract_usage_breakdown(payload)

    def cost(self, payload: dict[str, Any], model: str) -> CostBreakdown | None:
        schedule, tokens = price_schedule_for_model(model), extract_usage_breakdown(payload)
        if schedule is None or tokens is None:
            return None
        return compute_cost_breakdown(tokens, schedule, output_includes_reasoning=True)

    def price_schedule(self, model: str) -> dict[str, Any] | None:
        return price_schedule_for_model(model)

    def served_by(self, model: str, payload: dict[str, Any]) -> dict[str, Any]:
        spec = MODELS.get(model)
        host = payload.get("provider") if isinstance(payload, dict) else None
        return {"api": self.name, "host": host, "pinned": list(spec.hosts) if spec else None}


ADAPTER = OpenRouterAdapter()
