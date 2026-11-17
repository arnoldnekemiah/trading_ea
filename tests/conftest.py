"""Shared fixtures. Tests marked `reference` import the old Python bot; they are skipped where it is absent
(CI then relies on the recorded fixtures in tests/fixtures, which were produced from it)."""

from __future__ import annotations

import pytest

from tools.parity import reference as ref


def pytest_collection_modifyitems(config, items):
    if ref.reference_available():
        return
    skip = pytest.mark.skip(reason=f"reference repo not found at {ref.REFERENCE_REPO}")
    for item in items:
        if "reference" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def gold_bars():
    cache: dict[str, object] = {}

    def load(timeframe: str):
        if timeframe not in cache:
            cache[timeframe] = ref.load_research_bars("XAUUSD", timeframe)
        return cache[timeframe]

    return load
