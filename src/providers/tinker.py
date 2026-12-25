"""Tinker (Thinking Machines) adapter: Inkling 2 Mini Base, and the Inkling 2 chat models.

Chat models (Inkling 2 Mini, Inkling 2 Small) use Tinker's OpenAI-compatible chat completions, with reasoning
in `reasoning_content`. They moved here from OpenRouter on 2026-12-12 (src/models.py ROUTES): DeepInfra cut
Inkling 2 Mini off at 65,536 tokens although it accepted 943,718, leaving 8 of 17 puzzles without an answer.

Inkling 2 Mini Base (released 2026-12-11) is the pretrained checkpoint Inkling 2 Mini was post-trained from. It
has no chat template of its own; it continues whatever tokens it's given. Will chose (2026-12-11) to show it
the puzzle exactly as the chat model Inkling 2 Mini sees it: the Inkling 2 chat template (chat_template.jinja in
thinkingmachines/Inkling-2-Mini) rendering the system prompt, the template's "Thinking effort level" message at
the effort our Inkling 2 Mini runs use (max = 0.99), and the puzzle as the user message. The two models share a
vocabulary, special tokens included. Whatever the base model writes next is its response (an invented
transcript is fine); generation stops at the chat model's end-of-turn token, the base model's own end of
text, or max_tokens.

Tinker's text prompts don't parse special tokens ("<|message_user|>" becomes ordinary characters), so the
rendered template is tokenized here with the model's tokenizer and sent as token IDs. The stored request is
those IDs, as sent; `input_text` decodes them, and response records also carry the rendered text
(`derived.rendered_prompt`). Response text shows any special tokens the model emits, verbatim.

Endpoint: Tinker's OpenAI-compatible API on the training-side service, which takes plain Tinker ids. Tinker
Serving (serving.thinkingmachines.dev) doesn't host the base model ("not available through ...") and serves
the chat models only at 256K context. Requests always stream, since a base model may write until the end of
its 512K context (~100 min at ~85 tokens/s).
Docs: docs/providers/tinker.md.
"""

from __future__ import annotations

from dataclasses import dataclass
import functools
import hashlib
import json
import os
from pathlib import Path
import re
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
)

API_BASE_URL = "https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1"
DEFAULT_BASE_URL = f"{API_BASE_URL}/completions"  # base models
CHAT_URL = f"{API_BASE_URL}/chat/completions"
API_KEY_ENV_VAR = "TINKER_API_KEY"
# Cloudflare answers urllib's default User-Agent with 403 "error code: 1010".
USER_AGENT = "llm-philosophy/1.0"

REPO_ROOT = Path(__file__).resolve().parents[2]
TOKENIZER_CACHE_DIR = REPO_ROOT / "tmp" / "tokenizers"  # tmp/ is gitignored; the file is 26 MB


@dataclass(frozen=True)
class Tokenizer:
    """The model's tokenizer.json on Hugging Face, pinned to a revision and checked by hash."""

    repo: str
    revision: str
    sha256: str

    @property
    def url(self) -> str:
        return f"https://huggingface.co/{self.repo}/resolve/{self.revision}/tokenizer.json"

    @property
    def cache_path(self) -> Path:
        return TOKENIZER_CACHE_DIR / f"{self.repo.replace('/', '__')}@{self.revision[:12]}.json"


@dataclass(frozen=True)
class TinkerModel:
    tinker_id: str  # Tinker model id (create_sampling_client(base_model=...) / the API's `model`)
    storage_provider: str  # maker dir under responses/
    display_name: str
    release_date: str
    max_output_tokens: int
    price_input: float  # USD per million tokens (Tinker "prefill")
    price_output: float  # Tinker "sample"
    # Chat models: the highest reasoning_effort. Base models instead: tokenizer, template effort, stop tokens.
    reasoning_effort: str | None = None
    tokenizer: Tokenizer | None = None
    template_effort: str | None = None  # effort rendered into the Inkling 2 template's "Thinking effort level"
    stop_token_ids: tuple[int, ...] = ()
    shutdown_date: str | None = None

    @property
    def is_chat(self) -> bool:
        return self.tokenizer is None


MODELS: dict[str, TinkerModel] = {
    "inkling-2-mini-base": TinkerModel(
        tinker_id="thinkingmachines/Inkling-2-Mini-Base",  # "64K train / 512K sample"
        storage_provider="thinkingmachines",
        display_name="Inkling 2 Mini Base",
        release_date="2026-12-11",
        max_output_tokens=524288,  # 512K sample context (also the tokenizer's model_max_length); not enforced
        price_input=0.15,
        price_output=0.5,
        tokenizer=Tokenizer(
            repo="thinkingmachines/Inkling-2-Mini-Base",
            revision="b733a3f3232b24bf3f8015d80ca16705d972d40a",
            sha256="7f332727f9a3f093dd452a39cc978e6757627e5dad1b0673aa4e75174f236dd6",
        ),
        template_effort="max",  # as our Inkling 2 Mini (chat) runs
        # <|content_model_end_sampling|> ends a model turn in the template (the chat model's eos);
        # <|endoftext|> is the base model's own eos (generation_config.json).
        stop_token_ids=(200006, 199999),
    ),
    # Chat models, moved from OpenRouter/DeepInfra 2026-12-12. Tinker: "64K train / 1M sample". Max output stays
    # 943,718 as stated in their earlier runs (OpenRouter's cap; within Tinker's 1M). Effort levels none ... xhigh,
    # max; "xhigh and max are the same level" (0.99).
    "inkling-2-mini": TinkerModel(
        tinker_id="thinkingmachines/Inkling-2-Mini",
        storage_provider="thinkingmachines",
        display_name="Inkling 2 Mini",
        release_date="2026-11-20",
        max_output_tokens=943718,
        price_input=0.15,
        price_output=0.5,
        reasoning_effort="max",
    ),
    "inkling-2-small": TinkerModel(
        tinker_id="thinkingmachines/Inkling-2-Small",
        storage_provider="thinkingmachines",
        display_name="Inkling 2 Small",
        release_date="2026-11-05",
        max_output_tokens=943718,
        price_input=0.3,
        price_output=1.0,
        reasoning_effort="max",
    ),
    # Moved 2026-12-25, when DeepInfra dropped it (its only OpenRouter host). Same stated max output as those runs.
    "inkling-small": TinkerModel(
        tinker_id="thinkingmachines/Inkling-Small:peft:262144",  # the 256K-context variant; the plain id is 64K
        storage_provider="thinkingmachines",
        display_name="Inkling-Small",
        release_date="2026-07-30",
        max_output_tokens=262144,
        price_input=0.58,
        price_output=1.44,
        reasoning_effort="max",
    ),
}

MAKER_NAMES: dict[str, str] = {"thinkingmachines": "Thinking Machines"}

# The Inkling 2 chat template (thinkingmachines/Inkling-2-Mini@5703cc2, chat_template.jinja), for a system
# message and a user message with text content. The effort message goes before the first non-system message.
INKLING2_EFFORT_LEVELS = {"none": 0.0, "minimal": 0.1, "low": 0.2, "medium": 0.7, "high": 0.9, "xhigh": 0.99, "max": 0.99}
_SPECIAL_TOKEN = re.compile(r"<\|[a-z_0-9]+\|>")


def render_inkling2_chat(system_prompt: str, user_prompt: str, effort: str) -> str:
    for text in (system_prompt, user_prompt):
        if _SPECIAL_TOKEN.search(text):
            raise ValueError("Prompt text contains a special-token string; it would tokenize as that token.")
    level = INKLING2_EFFORT_LEVELS[effort]
    level_text = "0" if level == 0.0 else str(level)  # as Jinja prints the float
    return (
        f"<|message_system|><|content_text|>{system_prompt}<|end_message|>"
        f"<|message_system|><|content_text|>Thinking effort level: {level_text}<|end_message|>"
        f"<|message_user|><|content_text|>{user_prompt}<|end_message|>"
    )


def parse_inkling2_chat(rendered: str) -> tuple[str, str]:
    """(system, user) text back from a rendered template."""
    system_text = user_text = ""
    for role, content in re.findall(r"<\|message_(system|user)\|><\|content_text\|>(.*?)<\|end_message\|>", rendered, re.S):
        if role == "user":
            user_text = content
        elif not content.startswith("Thinking effort level: ") and not system_text:
            system_text = content
    return system_text, user_text


@functools.cache
def load_tokenizer(spec: Tokenizer) -> Any:
    """The `tokenizers` Tokenizer, downloaded once into tmp/tokenizers/ and checked against its hash."""
    from tokenizers import Tokenizer as HFTokenizer

    path = spec.cache_path
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(spec.url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=300) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != spec.sha256:
            raise RuntimeError(f"{spec.url} doesn't match its pinned sha256; not using it")
        path.write_bytes(data)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != spec.sha256:
        raise RuntimeError(f"{path} doesn't match its pinned sha256; delete it to download again")
    return HFTokenizer.from_file(str(path))


def require_api_key() -> str:
    value = os.getenv(API_KEY_ENV_VAR)
    if not value:
        raise EnvironmentError(f"Missing {API_KEY_ENV_VAR} for Tinker API access")
    return value


def build_chat_request(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None = None,
    reasoning_effort: Any = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    spec = MODELS[model]
    payload: dict[str, Any] = {
        "model": spec.tinker_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_output_tokens if max_output_tokens is not None else spec.max_output_tokens,
        "reasoning_effort": reasoning_effort if reasoning_effort is not None else spec.reasoning_effort,
    }
    for key, value in (("temperature", temperature), ("top_p", top_p), ("top_k", top_k), ("seed", seed)):
        if value is not None:
            payload[key] = value
    payload["stream"] = True
    payload["stream_options"] = {"include_usage": True}
    return payload


def build_completion_request(
    *,
    system_prompt: str,
    user_prompt: str,
    model: str,
    max_output_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    seed: int | None = None,
    encode: Callable[[str], list[int]] | None = None,
) -> dict[str, Any]:
    spec = MODELS[model]
    rendered = render_inkling2_chat(system_prompt, user_prompt, spec.template_effort)
    if encode is None:
        tokenizer = load_tokenizer(spec.tokenizer)
        encode = lambda text: tokenizer.encode(text, add_special_tokens=False).ids  # noqa: E731
    payload: dict[str, Any] = {
        "model": spec.tinker_id,
        "prompt": encode(rendered),
        "max_tokens": max_output_tokens if max_output_tokens is not None else spec.max_output_tokens,
        "stop_token_ids": list(spec.stop_token_ids),
    }
    for key, value in (("temperature", temperature), ("top_p", top_p), ("top_k", top_k), ("seed", seed)):
        if value is not None:
            payload[key] = value
    payload["stream"] = True
    payload["stream_options"] = {"include_usage": True}
    return payload


def decode_prompt(model: str, request: dict[str, Any]) -> str:
    prompt = request.get("prompt")
    if isinstance(prompt, str):
        return prompt
    if not isinstance(prompt, list) or model not in MODELS or MODELS[model].tokenizer is None:
        return ""
    return load_tokenizer(MODELS[model].tokenizer).decode(prompt, skip_special_tokens=False)


def _iter_sse_events(response: Any) -> Iterator[dict[str, Any]]:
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
                raise RuntimeError(f"Tinker stream error: {json.dumps(event['error'])}")
            yield event
        if not line_bytes:
            return


def reconstruct_stream_payload(events: list[dict[str, Any]]) -> dict[str, Any]:
    """A non-streaming-shaped payload from stream events (top-level fields kept as sent): a text_completion for
    /completions, a chat.completion (content plus reasoning_content) for chat chunks."""
    payload: dict[str, Any] = {}
    text: list[str] = []
    reasoning: list[str] = []
    chat = False
    finish_reason = None
    for event in events:
        for key, value in event.items():
            if key != "choices" and value is not None:
                payload[key] = value
        chat = chat or event.get("object") == "chat.completion.chunk"
        for choice in event.get("choices") or []:
            delta = choice.get("delta") or {}
            for source, sink in ((choice.get("text"), text), (delta.get("content"), text), (delta.get("reasoning_content"), reasoning)):
                if isinstance(source, str):
                    sink.append(source)
            if choice.get("finish_reason") is not None:
                finish_reason = choice["finish_reason"]
    if chat:
        payload["object"] = "chat.completion"
        message = {"role": "assistant", "content": "".join(text), "reasoning_content": "".join(reasoning) or None}
        payload["choices"] = [{"index": 0, "message": message, "finish_reason": finish_reason, "logprobs": None}]
    else:
        payload["object"] = "text_completion"
        payload["choices"] = [{"index": 0, "text": "".join(text), "finish_reason": finish_reason, "logprobs": None}]
    return payload


def send_completion_request(
    payload: dict[str, Any],
    *,
    api_key: str,
    base_url: str | None = None,
    timeout_s: float = READ_TIMEOUT_S,
    progress_callback: Callable[[int], None] | None = None,
    sse_event_path: Path | None = None,
) -> dict[str, Any]:
    if base_url is None:
        base_url = CHAT_URL if "messages" in payload else DEFAULT_BASE_URL
    request = urllib.request.Request(
        base_url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            if payload.get("stream") is not True:
                return json.loads(response.read().decode("utf-8"))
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
                    for choice in event.get("choices") or []:
                        delta = choice.get("delta") or {}
                        for piece in (choice.get("text"), delta.get("content"), delta.get("reasoning_content")):
                            if isinstance(piece, str):
                                streamed_chars += len(piece)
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
        raise RuntimeError(f"Tinker API error {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Tinker API connection error: {exc}") from exc


def extract_output_text(payload: dict[str, Any]) -> str:
    for choice in payload.get("choices") or []:
        if not isinstance(choice, dict):
            continue
        if isinstance(choice.get("text"), str):
            return choice["text"]
        message = choice.get("message")
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            return message["content"]
    return ""


def extract_usage_breakdown(payload: dict[str, Any]) -> TokenBreakdown | None:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return None
    input_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
    return TokenBreakdown(
        input_tokens=input_tokens if isinstance(input_tokens, int) else None,
        reasoning_tokens=None,
        output_tokens=output_tokens if isinstance(output_tokens, int) else None,
    )


def price_schedule_for_model(model: str) -> dict[str, Any] | None:
    spec = MODELS.get(model)
    if spec is None:
        return None
    return {"currency": "usd", "unit": "per_million_tokens", "input": spec.price_input, "output": spec.price_output}


class TinkerAdapter(ProviderAdapter):
    name = "tinker"

    def models(self) -> list[str]:
        return sorted(MODELS)

    def api_model(self, model: str) -> str:
        return MODELS[model].tinker_id

    def storage(self, model: str) -> tuple[str, str]:
        return MODELS[model].storage_provider, model

    def storage_providers(self) -> set[str]:
        return {spec.storage_provider for spec in MODELS.values()}

    def display_model(self, model: str) -> str:
        spec = MODELS.get(model)
        return spec.display_name if spec is not None else model

    def display_provider(self, storage_provider: str) -> str:
        return f"{MAKER_NAMES.get(storage_provider, storage_provider)} (via Tinker)"

    def release_date(self, model: str) -> str | None:
        spec = MODELS.get(model)
        return spec.release_date if spec is not None else None

    def shutdown_date(self, model: str) -> str | None:
        spec = MODELS.get(model)
        return spec.shutdown_date if spec is not None else None

    def max_output_tokens(self, model: str) -> int | None:
        spec = MODELS.get(model)
        return spec.max_output_tokens if spec is not None else None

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
        # Always streams (see module docstring), whatever `stream` the caller asked for.
        if MODELS[model].is_chat:
            return build_chat_request(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                max_output_tokens=options.max_output_tokens,
                reasoning_effort=options.reasoning,
                temperature=options.temperature,
                top_p=options.top_p,
                top_k=options.top_k,
                seed=options.seed,
            )
        return build_completion_request(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            max_output_tokens=options.max_output_tokens,
            temperature=options.temperature,
            top_p=options.top_p,
            top_k=options.top_k,
            seed=options.seed,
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
        payload = send_completion_request(
            request, api_key=api_key, progress_callback=progress, sse_event_path=sse_event_path
        )
        return SendResult(payload=payload, output_text=extract_output_text(payload))

    def input_text(self, request: dict[str, Any]) -> tuple[str, str]:
        if "messages" in request:
            return chat_messages_input_text(request)
        model = next((m for m, spec in MODELS.items() if spec.tinker_id == request.get("model")), "")
        return parse_inkling2_chat(decode_prompt(model, request))

    def derived_extras(self, model: str, request: dict[str, Any]) -> dict[str, Any]:
        if "prompt" not in request:
            return {}
        return {"rendered_prompt": decode_prompt(model, request)}

    def supports_reasoning(self, model: str) -> bool:
        spec = MODELS.get(model)
        return spec is not None and spec.is_chat

    def output_text(self, payload: dict[str, Any]) -> str:
        return extract_output_text(payload)

    def thinking_blocks(self, payload: dict[str, Any]) -> list[str]:
        message = payload["choices"][0].get("message")  # absent for a base model's raw continuation
        reasoning = (message or {}).get("reasoning_content")
        return [reasoning] if reasoning else []

    def usage(self, payload: dict[str, Any]) -> TokenBreakdown | None:
        return extract_usage_breakdown(payload)

    def cost(self, payload: dict[str, Any], model: str) -> CostBreakdown | None:
        schedule, tokens = price_schedule_for_model(model), extract_usage_breakdown(payload)
        if schedule is None or tokens is None:
            return None
        return compute_cost_breakdown(tokens, schedule, output_includes_reasoning=True)

    def price_schedule(self, model: str) -> dict[str, Any] | None:
        return price_schedule_for_model(model)

    def reports_reasoning_tokens(self, model: str) -> bool:
        return False  # Tinker's usage doesn't split out reasoning tokens

    def served_by(self, model: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"api": self.name, "host": "Thinking Machines"}


ADAPTER = TinkerAdapter()
