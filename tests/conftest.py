"""Shared pytest hooks."""

from __future__ import annotations

import pytest


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip live tests parametrized with a model that the provider has shut down.

    The parametrize lists keep retired models as a record of what was verified while
    the model was reachable; they just can't run anymore.
    """
    from src.models import unreachable_model_names

    unreachable = unreachable_model_names()
    for item in items:
        if "live" not in item.keywords:
            continue
        callspec = getattr(item, "callspec", None)
        model = callspec.params.get("model") if callspec is not None else None
        if model in unreachable:
            item.add_marker(pytest.mark.skip(reason=f"{model} is unreachable (src/models.py)"))
