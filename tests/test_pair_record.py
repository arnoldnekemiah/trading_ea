"""PRD 16 B54 (3), (4): each pair's tested record (tools/pairrecord.py -> PairRecord.mqh) and the forward-test range
the panel draws from it.

The panel cannot carry every tested trade, so it uses the normal form of the range of
`tools.reports.gate.forward_inside_range` (avg -/+ 1.645 sd / sqrt(n)). Here it is held against the bootstrap
itself on every recorded pair: from 5 to 40 forward trades both ends agree within 12% of the range's width (the
largest gap, 11.8%, is E2 USDJPY at 5 trades, whose R values are the most skewed).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from tools import pairrecord as pr
from tools.reports import gate

ROOT = Path(__file__).resolve().parents[1]
PANEL_VIEW = ROOT / "mql5" / "Include" / "Neke" / "PanelView.mqh"
ROWS = pr.load_table()
VALUES = pr.load_r_values()


def test_the_mql5_file_is_the_committed_table():
    assert pr.TARGET.read_text() == pr.render(ROWS), "run `python -m tools.pairrecord mql5`"


def test_each_summary_is_its_own_r_values():
    assert len(ROWS) == len(VALUES) == 19
    for row in ROWS:
        r = pd.Series(VALUES[f"{row['slot']}-{row['base']}"])
        got = pr.summary(r)
        assert got["trades"] == row["trades"] and got["sum_r"] == pytest.approx(row["sum_r"], abs=1e-3)
        assert got["avg_r"] == pytest.approx(row["avg_r"], abs=1e-5)
        assert got["sd_r"] == pytest.approx(row["sd_r"], abs=1e-5)
        assert got["pf"] == pytest.approx(row["pf"], abs=1e-3)


def test_the_verdicts_are_the_ones_of_their_tests():
    verdict = {(r["slot"], r["base"]): r["verdict"] for r in ROWS}
    old = [k for k in verdict if k[0] in ("E1L", "E1U", "E2", "E3", "E5", "E6")]
    assert len(old) == 16 and all(verdict[k] == pr.FAILED for k in old)  # none passed the gate (9.3)
    assert verdict[("E7", "USTEC")] == "not refuted"  # B53 K1B
    assert verdict[("E8", "USTEC")] == "passes B53"  # B53 K2 on the Nasdaq 100
    assert verdict[("E8", "US500")] == "not refuted"
    for row in ROWS:
        assert row["engine"] == pr.ENGINE_NAMES[row["slot"]]


@pytest.mark.parametrize("n", [5, 10, 20, 40])
def test_the_panels_range_is_the_bootstrap_range(n):
    for row in ROWS:
        backtest = pd.Series(VALUES[f"{row['slot']}-{row['base']}"])
        _, low, high = gate.forward_inside_range(backtest, pd.Series([0.0] * n))
        n_low, n_high = gate.forward_range_normal(row["avg_r"], row["sd_r"], n)
        width = high - low
        assert abs(n_low - low) < 0.12 * width and abs(n_high - high) < 0.12 * width, (row["slot"], row["base"], n)


def test_the_hand_worked_range_of_testpanel():
    # TestPanel.mqh, same numbers: tested 0.1R a trade, sd 1.2; 16 forward trades
    low, high = gate.forward_range_normal(0.1, 1.2, 16)
    assert (low, high) == (pytest.approx(-0.3935), pytest.approx(0.5935))
    assert low <= 8.0 / 16 <= high and not low <= 10.0 / 16 <= high


def test_the_mql5_constants_are_the_gates():
    text = PANEL_VIEW.read_text()
    assert re.search(rf"#define NK_FORWARD_Z\s+{gate.FORWARD_Z}\b", text)
    assert re.search(rf"#define NK_FORWARD_WEEKS\s+{gate.GATE_FORWARD_WEEKS}\b", text)
