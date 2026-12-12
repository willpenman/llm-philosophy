"""Model catalog invariants: every supported model is fully described and resolvable."""

from __future__ import annotations

from datetime import date

import pytest

from src.models import (
    ADAPTERS,
    ROUTES,
    UNREACHABLE_MODELS,
    adapter_for,
    adapter_for_record,
    all_models,
    retiring_models,
    select_models,
)

ALL_SPECS = all_models(include_unreachable=True)


# CATALOG COMPLETENESS (catches a half-added model)
@pytest.mark.parametrize("spec", ALL_SPECS, ids=lambda s: s.model)
def test_model_resolves_to_exactly_its_adapter(spec) -> None:
    assert adapter_for(spec.model).name == spec.runner_provider


@pytest.mark.parametrize("spec", ALL_SPECS, ids=lambda s: s.model)
def test_new_records_read_back_with_the_adapter_that_wrote_them(spec) -> None:
    served_by = ADAPTERS[spec.runner_provider].served_by(spec.model, {})
    adapter = adapter_for_record(spec.provider, served_by["api"])
    assert adapter is not None and adapter.name == spec.runner_provider


# RECORD READING AND ROUTES
def test_records_without_served_by_read_with_the_directory_default() -> None:
    # Everything before 2026-12-10 came from the maker's own API, or Fireworks for open weights.
    assert adapter_for_record("openai").name == "openai"
    assert adapter_for_record("gemini").name == "gemini"
    assert adapter_for_record("deepseek").name == "fireworks"
    assert adapter_for_record("openai", "openrouter").name == "openrouter"


def test_routed_models_run_on_their_route_and_are_listed_once() -> None:
    models = [spec.model for spec in ALL_SPECS]
    for model, route in ROUTES.items():
        assert adapter_for(model).name == route
        assert models.count(model) == 1


@pytest.mark.parametrize("spec", ALL_SPECS, ids=lambda s: s.model)
def test_model_has_limits_price_and_release_date(spec) -> None:
    adapter = ADAPTERS[spec.runner_provider]
    assert isinstance(adapter.max_output_tokens(spec.model), int)
    assert adapter.price_schedule(spec.model) is not None
    assert spec.release_date is not None
    assert spec.display_name


def test_unreachable_entries_name_supported_models() -> None:
    known = {(spec.provider, spec.model) for spec in ALL_SPECS}
    assert UNREACHABLE_MODELS <= known


def test_unknown_model_raises() -> None:
    with pytest.raises(ValueError, match="Unknown model"):
        adapter_for("not-a-model")


# SELECTION (ALL / RETIRING / names)
def test_all_excludes_unreachable() -> None:
    selected = select_models(["ALL"])
    assert selected and not any(spec.unreachable for spec in selected)


def test_retiring_selects_reachable_models_with_future_shutdown() -> None:
    today = date(2026, 12, 4)
    retiring = retiring_models(today)
    assert retiring
    for spec in retiring:
        assert not spec.unreachable
        assert spec.shutdown_date is not None and spec.shutdown_date >= today.isoformat()
    assert {s.model for s in select_models(["RETIRING"], today=today)} == {s.model for s in retiring}


def test_retiring_is_empty_after_shutdown_dates_pass() -> None:
    assert retiring_models(date(2099, 1, 1)) == []


def test_select_by_display_name_and_provider_filter() -> None:
    assert [s.model for s in select_models(["GPT 5.4"])] == ["gpt-5.4-2026-03-05"]
    assert all(s.runner_provider == "anthropic" for s in select_models(["ALL"], ["anthropic"]))
