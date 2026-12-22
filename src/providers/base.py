"""The interface every provider adapter implements.

Each provider module (openai.py, anthropic.py, ...) keeps its own request builders,
senders, and model metadata, and exposes one `ADAPTER` instance that maps those onto
this interface. The runner, batch runner, baselines, and readers only talk to adapters,
so provider quirks stay inside the provider module.
"""

from __future__ import annotations

from dataclasses import dataclass
import http.client
import json
from pathlib import Path
import re
import socket
from typing import Any, Callable, NoReturn
import urllib.request

from src.costs import CostBreakdown, TokenBreakdown


# How long a connection may go without receiving anything before we give up. Models can reason silently for a long
# time, and a non-streamed reply is one long silence, so this is generous; dead connections are caught much
# sooner by the TCP keepalive below.
READ_TIMEOUT_S = 2 * 60 * 60

# Probe an idle connection after 60s, then every 30s; 8 missed probes (~5 min) end it with an error. The probes also
# stop routers from dropping a connection that's silent because the model is thinking.
KEEPALIVE_SOCKET_OPTIONS: list[tuple[int, int, int]] = [
    (socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1),
    # macOS calls the idle time TCP_KEEPALIVE, Linux TCP_KEEPIDLE
    (socket.IPPROTO_TCP, getattr(socket, "TCP_KEEPIDLE", None) or getattr(socket, "TCP_KEEPALIVE", 0x10), 60),
    (socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 30),
    (socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 8),
]


class _KeepAliveConnection(http.client.HTTPSConnection):
    def connect(self) -> None:
        super().connect()
        for option in KEEPALIVE_SOCKET_OPTIONS:
            self.sock.setsockopt(*option)


class _KeepAliveHandler(urllib.request.HTTPSHandler):
    def https_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_KeepAliveConnection, req, context=self._context)


# Every urllib-based adapter gets keepalive through plain urllib.request.urlopen.
urllib.request.install_opener(urllib.request.build_opener(_KeepAliveHandler))


@dataclass(frozen=True)
class RunOptions:
    """Per-run overrides. None means "use the model default"."""

    max_output_tokens: int | None = None
    temperature: float | None = None
    top_p: float | None = None
    top_k: int | None = None
    # Provider-specific reasoning config: OpenAI `reasoning` dict, Anthropic `thinking`
    # dict, Gemini `thinking_config` dict, Fireworks `reasoning_effort` string.
    reasoning: Any = None
    output_config: dict[str, Any] | None = None  # Anthropic only
    seed: int | None = None  # OpenAI only


@dataclass(frozen=True)
class SendResult:
    payload: dict[str, Any]
    output_text: str


@dataclass(frozen=True)
class Thinking:
    """The reasoning stored with a response, and what kind of text it is."""

    #: "raw": the model's own reasoning. "summary": the maker's summary of it. "hidden": the model reasoned but no
    #: text came back. "none": it didn't reason (or, for a base model, any reasoning is part of the answer).
    form: str
    #: In order. "" is a stretch of reasoning the maker returned without any text.
    blocks: tuple[str, ...] = ()


# A summary heading: "**Weighing the metaphor**" and a blank line. Some hosts run it onto the previous sentence.
SUMMARY_HEADING = re.compile(r"(?:^|(?<=[\s.!?:;)\]\"'”’…]))(?=\*\*[^*\n]+\*\*[ \t]*\n\n)")


def split_summary(text: str) -> list[str]:
    """OpenAI and Google summarize reasoning in titled sections; one block per section."""
    return [section.strip() for section in SUMMARY_HEADING.split(text) if section.strip()]


def text_from_blocks(blocks: Any) -> str:
    """Plain text from a string or a list of provider content blocks."""
    if isinstance(blocks, str):
        return blocks
    if isinstance(blocks, list):
        parts: list[str] = []
        for item in blocks:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "\n\n".join(parts)
    return ""


def chat_messages_input_text(request: dict[str, Any]) -> tuple[str, str]:
    """(system, user) text from a chat-completions style `messages` list."""
    system_text = ""
    user_text = ""
    for message in request.get("messages") or []:
        if not isinstance(message, dict):
            continue
        if message.get("role") == "system":
            system_text = text_from_blocks(message.get("content"))
        elif message.get("role") == "user":
            user_text = text_from_blocks(message.get("content"))
    return system_text, user_text


def price_schedule_from_table(
    table: dict[str, dict[str, float | None]], model: str
) -> dict[str, Any] | None:
    schedule = table.get(model)
    if schedule is None:
        return None
    return {
        "currency": "usd",
        "unit": "per_million_tokens",
        "input": schedule["input"],
        "output": schedule["output"],
    }


class ProviderAdapter:
    """Base adapter. Subclasses override what differs per provider."""

    #: Runner key used on the CLI (--provider) and in batch display, e.g. "openai", "xai".
    name: str = ""
    #: Whether runs stream by default.
    default_stream: bool = True

    # --- Model catalog -------------------------------------------------------------
    def models(self) -> list[str]:
        """Runnable model ids, as stored under responses/<provider>/<model>/."""
        raise NotImplementedError

    def supports(self, model: str) -> bool:
        return model in self.models()

    def api_model(self, model: str) -> str:
        """The model id sent to the provider API."""
        return model

    def storage(self, model: str) -> tuple[str, str]:
        """(storage provider dir, storage model dir) for responses/<provider>/<model>/."""
        return self.name, model

    def storage_providers(self) -> set[str]:
        """Storage provider dirs whose records this adapter can read."""
        return {self.name}

    def display_model(self, model: str) -> str:
        return model

    def display_provider(self, storage_provider: str) -> str:
        return storage_provider

    def release_date(self, model: str) -> str | None:
        return None

    def shutdown_date(self, model: str) -> str | None:
        return None

    def max_output_tokens(self, model: str) -> int | None:
        return None

    def supports_reasoning(self, model: str) -> bool:
        return False

    def rate_limit(self, model: str) -> tuple[str, Any] | None:
        """(limit group, RateLimit) for pacing requests, or None if unknown/unlimited."""
        return None

    def spend_budget(self, model: str) -> tuple[str, float] | None:
        """(budget group, USD) when the provider caps the summed worst-case cost of in-flight
        requests (OpenRouter's in-flight spending budget); None otherwise."""
        return None

    def worst_case_cost(self, model: str, request: dict[str, Any] | None) -> float | None:
        """USD the provider holds for this request while it runs (needed when spend_budget is set)."""
        return None

    # --- Requests --------------------------------------------------------------------
    def require_api_key(self) -> str:
        raise NotImplementedError

    def build_request(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        options: RunOptions,
        stream: bool,
    ) -> dict[str, Any]:
        raise NotImplementedError

    def request_max_tokens(self, request: dict[str, Any]) -> int | None:
        value = request.get("max_tokens")
        return value if isinstance(value, int) else None

    def send(
        self,
        request: dict[str, Any],
        *,
        api_key: str,
        stream: bool,
        progress: Callable[[int], None] | None = None,
        sse_event_path: Path | None = None,
    ) -> SendResult:
        """Send the request; `progress` receives cumulative streamed output chars."""
        raise NotImplementedError

    def special_settings(self, options: RunOptions, model: str) -> str | None:
        """Label for non-default sampling settings when none is given explicitly.

        None means "default". Only providers that auto-label override this.
        """
        return None

    # --- Reading payloads -----------------------------------------------------------
    def input_text(self, request: dict[str, Any]) -> tuple[str, str]:
        raise NotImplementedError

    def output_text(self, payload: dict[str, Any]) -> str:
        raise NotImplementedError

    def thinking_blocks(self, payload: dict[str, Any]) -> list[str]:
        """Reasoning in the payload, in order, with "" for a block that came back without text."""
        return []

    def thinking_is_summary(self, payload: dict[str, Any]) -> bool:
        """Whether `thinking_blocks` are the maker's summary rather than the model's own reasoning."""
        return False

    def reasoned(self, payload: dict[str, Any]) -> bool:
        """Whether the payload shows the model reasoned, readable or not."""
        usage = self.usage(payload)
        return usage is not None and bool(usage.reasoning_tokens)

    def thinking(self, payload: dict[str, Any]) -> Thinking:
        blocks = tuple(block.strip() for block in self.thinking_blocks(payload))
        if any(blocks):
            return Thinking("summary" if self.thinking_is_summary(payload) else "raw", blocks)
        return Thinking("hidden" if self.reasoned(payload) else "none", blocks)

    def usage(self, payload: dict[str, Any]) -> TokenBreakdown | None:
        return None

    def cost(self, payload: dict[str, Any], model: str) -> CostBreakdown | None:
        return None

    def price_schedule(self, model: str) -> dict[str, Any] | None:
        return None

    def reasoning_disabled(self, options: RunOptions, model: str) -> bool:
        return False

    def reports_reasoning_tokens(self, model: str) -> bool:
        """False when the API folds thinking into output tokens (summary shows them combined)."""
        return True

    def served_by(self, model: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Where a response came from, for `derived.served_by`: the API we called and the host that ran it."""
        return {"api": self.name, "host": self.name}

    def derived_extras(self, model: str, request: dict[str, Any]) -> dict[str, Any]:
        """More `derived` fields for response records, e.g. Tinker's prompt as text when it was sent as token IDs."""
        return {}

    def served_model(self, payload: dict[str, Any]) -> str | None:
        """The model id the provider says produced `payload`, when it reports one."""
        value = payload.get("model")
        return value if isinstance(value, str) else None

    def finish_reason(self, payload: dict[str, Any]) -> str | None:
        """Why generation ended (stop, length, refusal, ...); None if the provider never said it ended."""
        for choice in payload.get("choices") or []:
            if isinstance(choice, dict) and choice.get("finish_reason"):
                return choice["finish_reason"]
        return None


class ServedModelMismatch(RuntimeError):
    """The provider answered with a different model than requested (a retired id redirected)."""


def check_served_model(adapter: ProviderAdapter, model: str, payload: Any) -> None:
    """Raise if the provider substituted another model, so its answer isn't archived under ours.

    Providers retire ids by silently pointing them at a newer model (xAI grok-3 → grok-4.3,
    Google gemini-3-pro-preview → gemini-3.1-pro-preview); a 200 alone doesn't prove the model
    still exists.
    """
    if not isinstance(payload, dict):
        return
    served = adapter.served_model(payload)
    expected = adapter.api_model(model)
    if served is not None and served != expected:
        raise ServedModelMismatch(
            f"Requested {expected} but the provider answered with {served}; not storing it. "
            "The id has probably been retired and redirected: add it to UNREACHABLE_MODELS."
        )


class TruncatedResponse(RuntimeError):
    """The connection ended before the provider said the response was finished."""


class PartialResponse(TruncatedResponse):
    """The request failed after some of the response had arrived; `payload` holds that part, to be stored."""

    def __init__(self, message: str, payload: dict[str, Any]) -> None:
        super().__init__(message)
        self.payload = payload


def raise_with_partial(exc: Exception, payload: dict[str, Any] | None) -> NoReturn:
    """Re-raise a mid-stream failure, attaching what had arrived (None if nothing had).

    Every streaming adapter calls this, whatever the failure (an error event, a dropped connection, a timeout):
    the partial text exists only in memory, and it was billed.
    """
    if not payload:
        raise exc
    message = str(exc) if isinstance(exc, RuntimeError) else f"{type(exc).__name__}: {exc}"
    raise PartialResponse(message, payload) from exc


def is_finished(adapter: ProviderAdapter, payload: Any) -> bool:
    """Whether the provider said the response ended (stored as `derived.completed`).

    A dropped connection can look like a normal end of stream (Python's HTTP reader reports plain EOF), so the
    provider's finish reason is the only proof. Hitting a length limit or refusing still counts as finished.
    """
    return isinstance(payload, dict) and adapter.finish_reason(payload) is not None


def check_finished(adapter: ProviderAdapter, model: str, payload: Any) -> None:
    """Raise if a response was cut off in transit. Call after storing it, so the partial text is kept."""
    if is_finished(adapter, payload):
        return
    error = payload.get("error") if isinstance(payload, dict) else None
    detail = f" ({json.dumps(error)})" if error else ""
    raise TruncatedResponse(
        f"{model}'s response was cut off before it finished{detail}. Stored with derived.completed = false; "
        "rerun with --resume or catch_up to get a whole one."
    )
