"""PRD 9.1 without the old bot or MetaTrader (what CI runs): the mirror of the MQL5 engines on the recorded
bars of tests/fixtures/parity against the decisions the reference made on them, recorded beside the bars: the
gold presets of PRD 7.2 and every built-in pair setting (tools/pairs.py). The volume-profile engine has no Python
mirror: it is compared with the reference inside MetaTrader (Scripts/Neke/Test_Parity, DecisionDump)."""

from __future__ import annotations

import gzip
from pathlib import Path

import pandas as pd
import pytest

from tools.fixtures import parity_cases
from tools.pairs import SPECS
from tools.parity.compare import compare_decisions, mirror_decisions

PARITY = Path(__file__).parent / "fixtures" / "parity"
CASES = {f"{name}-{symbol}": (symbol, ref_name, tf, params) for name, symbol, ref_name, tf, params in parity_cases()}


def read(name: str) -> pd.DataFrame:
    with gzip.open(PARITY / name, "rt") as f:
        return pd.read_csv(f, keep_default_na=False)


@pytest.mark.parametrize("case", sorted(CASES))
def test_an_engine_decides_on_the_recorded_bars_as_the_reference_did(case):
    symbol, reference_name, timeframe, params = CASES[case]
    if reference_name == "volume_profile":
        pytest.skip("no Python mirror: checked in MetaTrader by Test_Parity")
    digits, point = SPECS[symbol]
    raw = read(f"{symbol}-{timeframe}-bars.csv.gz")
    bars = raw.set_index(pd.to_datetime(raw["time_utc"], unit="s", utc=True))
    expected = read(f"{case}-expected.csv.gz")
    for col in ("entry", "sl", "tp"):
        expected[col] = pd.to_numeric(expected[col], errors="coerce")
    first = int(expected["time_utc"].iloc[0])
    actual = mirror_decisions(bars, reference_name, timeframe, params, symbol, digits, point, first)
    result = compare_decisions(expected, actual, point)
    months = (int(expected["time_utc"].iloc[-1]) - first) / 86400 / 30.4
    assert months >= 12, "PRD Phase 2: parity on at least 12 months of bars"
    assert result.passed and not result.reason_mismatches, result.summary() + f" {result.reason_mismatches[:3]}"


def test_every_built_in_pair_setting_has_a_parity_fixture():
    for case in CASES:
        assert (PARITY / f"{case}-expected.csv.gz").exists(), case
