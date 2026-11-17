"""PRD 9.1 without the old bot or MetaTrader (what CI runs): the mirror of the MQL5 engines on the recorded
bars of tests/fixtures/parity against the decisions the reference made on them, recorded beside the bars."""

from __future__ import annotations

import gzip
from pathlib import Path

import pandas as pd
import pytest

from tools.parity.compare import compare_decisions, mirror_decisions
from tools.parity.presets import PRESETS

PARITY = Path(__file__).parent / "fixtures" / "parity"


def read(name: str) -> pd.DataFrame:
    with gzip.open(PARITY / name, "rt") as f:
        return pd.read_csv(f, keep_default_na=False)


@pytest.mark.parametrize("name", sorted(PRESETS))
def test_a_preset_decides_on_the_recorded_bars_as_the_reference_did(name):
    reference_name, timeframe, params = PRESETS[name]
    raw = read(f"XAUUSD-{timeframe}-bars.csv.gz")
    bars = raw.set_index(pd.to_datetime(raw["time_utc"], unit="s", utc=True))
    expected = read(f"{name}-XAUUSD-expected.csv.gz")
    for col in ("entry", "sl", "tp"):
        expected[col] = pd.to_numeric(expected[col], errors="coerce")
    first = int(expected["time_utc"].iloc[0])
    actual = mirror_decisions(bars, reference_name, timeframe, params, "XAUUSD", 3, 0.001, first)
    result = compare_decisions(expected, actual, 0.001)
    months = (int(expected["time_utc"].iloc[-1]) - first) / 86400 / 30.4
    assert months >= 12, "PRD Phase 2: parity on at least 12 months of bars"
    assert result.signals_expected > 10
    assert result.passed and not result.reason_mismatches, result.summary()
