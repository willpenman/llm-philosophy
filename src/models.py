"""Model catalog across providers.

One place to answer: which adapter runs a model, where its responses are stored, what
it's called, and whether it can still be called (unreachable / retiring soon).
Per-model metadata (limits, prices, aliases, dates) lives in each provider module.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from src.providers import anthropic, fireworks, gemini, grok, openai, openrouter, tinker
from src.providers.base import ProviderAdapter

ADAPTERS: dict[str, ProviderAdapter] = {
    adapter.name: adapter
    for adapter in (
        openai.ADAPTER,
        anthropic.ADAPTER,
        gemini.ADAPTER,
        grok.ADAPTER,
        fireworks.ADAPTER,
        openrouter.ADAPTER,
        tinker.ADAPTER,
    )
}

# Models that moved to another adapter: id -> adapter that runs it now. The adapter it moved from
# keeps its metadata so old records still read correctly (records say which API wrote them in
# derived.served_by.api; records without it predate 2026-12-10 and came from the directory's default adapter).
ROUTES: dict[str, str] = {
    "gpt-4o-2024-05-13": "openrouter",  # OpenAI shut it down 2026-10-23; Azure serves it via OpenRouter
    "gpt-5-2025-08-07": "openrouter",  # OpenAI shut these down 2026-12-11; Azure serves them via OpenRouter
    "gpt-5-mini-2025-08-07": "openrouter",
    "gpt-5-nano-2025-08-07": "openrouter",
    "deepseek-v3p2": "openrouter",  # Fireworks dropped it 2026-12-04; moving off Fireworks 2026-12-10
    "llama-v3p3-70b-instruct": "openrouter",  # same
    # OpenRouter's DeepInfra endpoint stopped Inkling 2 Mini at 65,536 tokens despite accepting 943,718 (8 of 17
    # puzzles truncated, 2026-12-11); Thinking Machines' own Tinker serves both Inkling 2 models.
    "inkling-2-mini": "tinker",
    "inkling-2-small": "tinker",
    "inkling-small": "tinker",  # DeepInfra, its only OpenRouter host, dropped it (404 "No endpoints found", 2026-12-25)
}

# Models that can no longer be called (provider shut them down, or the host dropped them).
# Format: (storage_provider, storage_model_name). Add the date discovered and context.
# Open-weights models may become reachable again if re-hosted; check before each run.
UNREACHABLE_MODELS: set[tuple[str, str]] = {
    ("qwen", "qwen3-vl-235b-thinking"),  # 2026-02: removed from Fireworks serverless
    ("qwen", "qwen2p5-vl-32b"),  # 2026-02: removed from Fireworks serverless
    ("xai", "grok-2-vision-1212"),  # 2026-03-21: discovered removed from Grok model list; note that grok 3 is also unlisted but IS reachable in practice
    ("anthropic", "claude-3-haiku-20240307"),  # 2026-04-25: API errors during fermi run; 2026-12-04: 404 "retired on 2026-04-20"
    ("kimi", "kimi-k2-instruct-0905"),  # 2026-04-25: API errors during fermi run
    ("anthropic", "claude-opus-4-20250514"),  # 2026-12-04: 404 "retired on 2026-06-15"
    ("openai", "gpt-4-0613"),  # 2026-12-04: 404 model_not_found (OpenAI shutdown 2026-10-23)
    # OpenAI shut these down 2026-12-11 (404 model_not_found "has been deprecated", probed 2026-12-11).
    # gpt-5, gpt-5-mini, gpt-5-nano now run on Azure through OpenRouter (ROUTES); nothing serves these three.
    ("openai", "gpt-5-pro-2025-10-06"),
    ("openai", "o3-2025-04-16"),
    ("openai", "o3-pro-2025-06-10"),
    # Open-weights entries mean "not served by our current host (Fireworks serverless)", not that
    # the weights are gone. Remove them when we move to a host that serves them.
    ("deepseek", "deepseek-v3p1"),  # 2026-12-04: Fireworks 404 "not deployed"; absent from serverless list
    ("kimi", "kimi-k2p5"),  # 2026-12-04: Fireworks 404 "not deployed"; absent from serverless list
    # gpt-4o-2024-05-13, deepseek-v3p2, llama-v3p3-70b-instruct: unreachable at their old host, now run via
    # OpenRouter (ROUTES). kimi-k2p5 and deepseek-v3p1 have no OpenRouter host that keeps reasoning / precision.
    # Redirected: the id still answers 200, but a newer model writes the answer (the payload's model
    # field says which). scripts/probe_models.py and the runner both catch this.
    ("xai", "grok-3"),  # retired 2026-05-15, redirects to grok-4.3 (seen 2026-12-10); last true record 2026-04-25
    ("xai", "grok-4-1-fast-reasoning"),  # same retirement and redirect; last true record 2026-04-25
    ("gemini", "gemini-3-pro-preview"),  # shut down 2026-03-09, routes to gemini-3.1-pro-preview; the four
    # runs it answered (2026-03-21 on) were moved to gemini-3.1-pro-preview/ with an `amended` note
    ("gemini", "gemini-2.5-pro"),  # routes to gemini-3.8-flash since 2026-12-01 (redirect seen 2026-12-10)
    ("gemini", "gemini-2.0-flash-lite-001"),  # shut down 2026-06-01; 404 "no longer available" 2026-12-10
}


@dataclass(frozen=True)
class ModelSpec:
    """A runnable model and where its responses live."""

    provider: str  # storage provider dir (openai, anthropic, deepseek, ...)
    model: str  # storage model dir
    display_name: str
    runner_provider: str  # adapter name (openai, anthropic, gemini, xai, fireworks, openrouter, tinker)
    release_date: str | None = None
    shutdown_date: str | None = None

    @property
    def unreachable(self) -> bool:
        """Listed in UNREACHABLE_MODELS, or past its announced shutdown date.

        The date check matters because a retired id may keep answering as another model that we
        can't detect (e.g. OpenRouter keeps the slug when a maker reroutes the id upstream).
        """
        if (self.provider, self.model) in UNREACHABLE_MODELS:
            return True
        return self.shutdown_date is not None and self.shutdown_date < date.today().isoformat()


def adapter_for(model: str, provider: str | None = None) -> ProviderAdapter:
    """The adapter that runs `model`. Pass `provider` (adapter name) to force one."""
    if provider is not None:
        if provider not in ADAPTERS:
            raise ValueError(f"Unknown provider {provider!r}; expected one of {sorted(ADAPTERS)}")
        return ADAPTERS[provider]
    if model in ROUTES:
        return ADAPTERS[ROUTES[model]]
    matches = [adapter for adapter in ADAPTERS.values() if adapter.supports(model)]
    if not matches:
        raise ValueError(
            f"Unknown model {model!r}. See `python -m scripts.list_models`, "
            "or pass --provider to override."
        )
    if len(matches) > 1:
        names = ", ".join(adapter.name for adapter in matches)
        raise ValueError(f"Model {model!r} matches several providers ({names}); pass --provider.")
    return matches[0]


def adapter_for_storage_provider(storage_provider: str) -> ProviderAdapter | None:
    """The default adapter for records stored under responses/<storage_provider>/."""
    for adapter in ADAPTERS.values():
        if storage_provider in adapter.storage_providers():
            return adapter
    return None


def served_by_api(record: dict) -> str | None:
    """The adapter name recorded in a stored record's derived.served_by (None for older records)."""
    served_by = (record.get("derived") or {}).get("served_by")
    return served_by.get("api") if isinstance(served_by, dict) else None


def adapter_for_record(storage_provider: str, api: str | None = None) -> ProviderAdapter | None:
    """The adapter that wrote a stored record, which decides how its payloads are read.

    `api` is the record's derived.served_by.api. A directory can mix APIs (responses/openai/
    gpt-4o-2024-05-13 has OpenAI Responses API records, then OpenRouter chat completions), so
    the record says. Records without it (before 2026-12-10) came from the directory's default
    adapter: the maker's own API, or Fireworks for open-weights makers.
    """
    if api in ADAPTERS:
        return ADAPTERS[api]
    return adapter_for_storage_provider(storage_provider)


def _spec(adapter: ProviderAdapter, model: str) -> ModelSpec:
    storage_provider, storage_model = adapter.storage(model)
    return ModelSpec(
        provider=storage_provider,
        model=storage_model,
        display_name=adapter.display_model(model),
        runner_provider=adapter.name,
        release_date=adapter.release_date(model),
        shutdown_date=adapter.shutdown_date(model),
    )


def all_models(*, include_unreachable: bool = False) -> list[ModelSpec]:
    """Every supported model (once, under the adapter that runs it), grouped by provider then sorted by id."""
    specs = [
        _spec(adapter, model)
        for adapter in ADAPTERS.values()
        for model in adapter.models()
        if adapter_for(model) is adapter
    ]
    if not include_unreachable:
        specs = [spec for spec in specs if not spec.unreachable]
    return specs


def unreachable_models() -> list[ModelSpec]:
    return [spec for spec in all_models(include_unreachable=True) if spec.unreachable]


def unreachable_model_names() -> set[str]:
    """Model ids (storage names) that can no longer be called."""
    return {spec.model for spec in unreachable_models()}


def retiring_models(today: date | None = None) -> list[ModelSpec]:
    """Reachable models whose provider has announced a shutdown date that hasn't passed."""
    today_iso = (today or date.today()).isoformat()
    return [
        spec
        for spec in all_models()
        if spec.shutdown_date is not None and spec.shutdown_date >= today_iso
    ]


def select_models(
    model_args: list[str] | None,
    provider_args: list[str] | None = None,
    *,
    today: date | None = None,
) -> list[ModelSpec]:
    """Resolve CLI model arguments: model ids/display names, ALL, and/or RETIRING."""
    specs = all_models()
    if provider_args:
        specs = [spec for spec in specs if spec.runner_provider in set(provider_args)]
    if not model_args or "ALL" in model_args:
        return specs
    wanted = set(model_args)
    retiring = (
        {(s.provider, s.model) for s in retiring_models(today)} if "RETIRING" in wanted else set()
    )
    return [
        spec
        for spec in specs
        if spec.model in wanted or spec.display_name in wanted or (spec.provider, spec.model) in retiring
    ]


def max_output_tokens_for(model: str) -> int | None:
    try:
        return adapter_for(model).max_output_tokens(model)
    except ValueError:
        return None


def display_names(storage_provider: str, model: str, api: str | None = None) -> tuple[str, str]:
    """(model display name, provider display name) for a stored record or a model.

    `api` is the record's derived.served_by.api (or the runner's name), which decides the provider
    label, e.g. "OpenAI" vs "OpenAI (via OpenRouter)" for gpt-4o-2024-05-13.
    """
    record_adapter = adapter_for_record(storage_provider, api)
    if record_adapter is None:
        return model, storage_provider
    try:
        model_display = adapter_for(model).display_model(model)
    except ValueError:
        model_display = record_adapter.display_model(model)
    return model_display, record_adapter.display_provider(storage_provider)


def release_date(storage_provider: str, model: str) -> str | None:
    try:
        return adapter_for(model).release_date(model)
    except ValueError:
        adapter = adapter_for_storage_provider(storage_provider)
        return adapter.release_date(model) if adapter is not None else None
