"""Shared pytest hooks."""

from __future__ import annotations

import pytest

# Live test module -> the adapter it exercises.
LIVE_MODULE_ADAPTERS = {
    "test_openai_live": "openai",
    "test_anthropic_live": "anthropic",
    "test_gemini_live": "gemini",
    "test_grok_live": "xai",
    "test_fireworks_live": "fireworks",
    "test_openrouter_live": "openrouter",
    "test_tinker_live": "tinker",
}


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip live tests for a model the provider has shut down, or that now runs elsewhere.

    The parametrize lists keep retired models as a record of what was verified while the model
    was reachable through that adapter; they just can't run anymore (e.g. gpt-4o-2024-05-13 moved
    from the OpenAI API to OpenRouter, src/models.py ROUTES).
    """
    from src.models import adapter_for, unreachable_model_names

    unreachable = unreachable_model_names()
    for item in items:
        if "live" not in item.keywords:
            continue
        callspec = getattr(item, "callspec", None)
        model = callspec.params.get("model") if callspec is not None else None
        if model is None:
            continue
        if model in unreachable:
            item.add_marker(pytest.mark.skip(reason=f"{model} is unreachable (src/models.py)"))
            continue
        module_adapter = LIVE_MODULE_ADAPTERS.get(item.module.__name__.rsplit(".", 1)[-1])
        try:
            runner = adapter_for(model).name
        except ValueError:
            continue
        if module_adapter is not None and runner != module_adapter:
            item.add_marker(pytest.mark.skip(reason=f"{model} now runs via {runner} (src/models.py ROUTES)"))
