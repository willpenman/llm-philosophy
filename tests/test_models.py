"""Model catalog invariants: every supported model is fully described and resolvable."""

from __future__ import annotations

from datetime import date

import pytest

from src.models import (
    ADAPTERS,
    UNREACHABLE_MODELS,
    adapter_for,
    adapter_for_storage_provider,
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
def test_storage_provider_reads_back_with_same_adapter(spec) -> None:
    adapter = adapter_for_storage_provider(spec.provider)
    assert adapter is not None and adapter.name == spec.runner_provider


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
    assert [s.model for s in select_models(["o3"])] == ["o3-2025-04-16"]
    assert all(s.runner_provider == "anthropic" for s in select_models(["ALL"], ["anthropic"]))
