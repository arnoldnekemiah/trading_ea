"""What a bigger lot does to the trades we have (tools/tester/lots.py, PRD 16 B52 part 1): the rescale of a
journal to one lot, the account walked through the trades, and the balance a lot needs, on hand-worked numbers.
No MetaTrader needed."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from tools.tester import lots


def journal() -> pd.DataFrame:
    """Three EURUSD trades as the EA journals them, at 10,000 USD and 0.5%: a win of 2R on a 10-pip stop
    (0.50 lots), a stop-out on a 20-pip stop (0.25 lots), a time exit at -0.5R on a 5-pip stop (1.00 lot)."""
    return pd.DataFrame(
        {
            "close_time_utc": pd.to_datetime(["2025-01-02 10:00", "2025-01-03 10:00", "2025-01-06 10:00"], utc=True),
            "open_price": [1.10000, 1.10000, 1.10000],
            "initial_sl": [1.09900, 1.10200, 1.09950],
            "volume": [0.50, 0.25, 1.00],
            "net": [100.0, -50.0, -25.0],
            "r": [2.0, -1.0, -0.5],
            "mae_r": [0.3, 0.98, 0.8],
            "exit": ["tp", "sl", "time"],
        }
    )


def per_lot(nets: list[float], worst: list[float], price: float = 1.1) -> pd.DataFrame:
    """Trades already at 1.00 lot: their results and their worst open losses, USD."""
    n = len(nets)
    return pd.DataFrame(
        {
            "when": pd.date_range("2025-01-02 10:00", periods=n, freq="1D", tz="UTC"),
            "price": [price] * n,
            "stop_pips": [10.0] * n,
            "net": nets,
            "worst": worst,
            "r": [v / 100.0 for v in nets],
            "exit": ["tp" if v > 0 else "sl" for v in nets],
        }
    )


def test_a_journal_is_brought_to_one_lot():
    t = lots.from_journal(journal())
    assert list(t["stop_pips"]) == pytest.approx([10.0, 20.0, 5.0])
    assert list(t["net"]) == pytest.approx([200.0, -200.0, -25.0])  # 100 / 0.50, -50 / 0.25, -25 / 1.00
    # the worst open loss: the excursion (30% of 100 USD; 80% of 50 USD), but never less than the loss it closed
    # with: the journal's 0.98 of a stop-out's 200 USD is 196, the trade lost 200
    assert list(t["worst"]) == pytest.approx([30.0, 200.0, 40.0])
    f = lots.facts(t)
    assert (f["trades"], f["losing_run"]) == (3, 2) and f["won_pct"] == pytest.approx(100 / 3)
    assert f["net_pips"] == pytest.approx(-2.5) and f["net_pips_stops_worse"] == pytest.approx(-3.5)  # one "sl"
    assert (f["stop_median"], f["stop_min"], f["stop_max"]) == pytest.approx((10.0, 5.0, 20.0))
    assert f["profit_factor"] == pytest.approx(200 / 225)
    assert lots.facts(lots.from_journal(journal().iloc[:0])) == {"trades": 0}


def test_the_account_is_walked_trade_by_trade_at_a_fixed_lot():
    t = per_lot([100.0, -300.0, 50.0], [50.0, 300.0, 20.0])
    w = lots.walk(t, 1.0, 1_000.0)
    assert (w["gone"], w["stuck"], w["taken"]) == (None, None, 3)
    assert w["end"] == pytest.approx(850.0) and w["fall_pct"] == pytest.approx(300 / 1100 * 100)
    half = lots.walk(t, 0.5, 1_000.0)  # half the lot: half of every result
    assert half["end"] == pytest.approx(925.0) and half["fall_pct"] == pytest.approx(150 / 1050 * 100)
    # 250 after the first trade; the second one's worst open loss of 300 reaches it
    gone = lots.walk(t, 1.0, 150.0)
    assert (gone["gone"], gone["end"], gone["fall_pct"], gone["taken"]) == (2, 0.0, 100.0, 2)
    assert lots.cell(gone) == "gone on trade 2 (2025-01-03)"
    # exactly the balance is gone too; one USD more comes through the second trade
    assert lots.walk(t, 1.0, 200.0)["gone"] == 2 and lots.walk(t, 1.0, 201.0)["gone"] is None
    assert lots.cell(w) == "850, fall 27%"


def test_a_lot_whose_margin_is_above_the_balance_is_not_opened():
    t = per_lot([100.0, -300.0, 50.0], [50.0, 300.0, 20.0])
    assert lots.margin(2.0, 1.1, 2000) == pytest.approx(110.0)
    never = lots.walk(t, 2.0, 100.0, leverage=2000)
    assert (never["stuck"], never["taken"], never["end"], never["gone"]) == (1, 0, 100.0, None)
    assert lots.cell(never, lots.margin(2.0, 1.1, 2000)) == "cannot be opened (margin 110 USD)"
    assert lots.walk(t, 2.0, 100.0, leverage=4000)["taken"] > 0  # 55 USD of margin: it opens
    # 0.5 lots from 160 USD: 210, then 60 after the loss (its worst, 150, was under 210); 27.50 USD of margin
    # is still there, so the third trade is taken
    assert lots.walk(t, 0.5, 160.0)["end"] == pytest.approx(85.0)
    # at 1:200 the margin of 0.5 lots is 275 USD: a balance of 300 opens the first trade (350 after it), the
    # second leaves 200, and the third is not opened: nothing can change the balance any more
    stuck = lots.walk(t, 0.5, 300.0, leverage=200)
    assert (stuck["stuck"], stuck["taken"], stuck["gone"]) == (3, 2, None) and stuck["end"] == pytest.approx(200.0)
    assert lots.cell(stuck) == "stops at trade 3 (2025-01-04) with 200 USD: too little to open another"


def test_the_balance_one_lot_needs():
    t = per_lot([100.0, -300.0, 50.0], [50.0, 300.0, 20.0])
    # not to be gone: more than 50, than 300 - 100, than 20 + 200 (the balance is 200 down before the third)
    assert lots.need(t, 100.0) == pytest.approx(220.0)
    # a fall of at most 30% from the high of 100 above the start: (100 + 200) / 0.3 - 100
    assert lots.need(t, 30.0) == pytest.approx(900.0)
    assert lots.need(t, 60.0) == pytest.approx(400.0)
    # ... and the walk agrees: from 900 the deepest fall is 300 of 1,000; it is linear in the lot
    assert lots.walk(t, 1.0, 900.0)["fall_pct"] == pytest.approx(30.0)
    assert lots.walk(t, 0.1, 90.0)["fall_pct"] == pytest.approx(30.0)
    free = 10**9  # no margin to speak of, so that only the losses decide
    assert lots.walk(t, 1.0, 221.0, leverage=free)["gone"] is None
    assert lots.walk(t, 1.0, 220.0, leverage=free)["gone"] == 3
    assert lots.need(t.iloc[:0], 30.0) == 0.0


def test_a_risk_percent_is_sized_as_the_ea_sizes():
    """Stops of 10 pips: 100 USD a lot. The mirror of NkSizePosition does the sizing (tools/mirror/risk.py)."""
    t = per_lot([-100.0, 200.0], [100.0, 30.0])
    w = lots.risk_walk(t, 2.0, 100.0)
    # 2 USD buys 0.02 lots; the loss takes 2.00; then 1.96 USD buys 0.01 lots (0.0196, never rounded up)
    assert (w["taken"], w["refused"], w["lot_max"]) == (2, 0, 0.02)
    assert w["end"] == pytest.approx(100.0 - 2.0 + 2.0) and w["fall_pct"] == pytest.approx(2.0)
    assert w["risk_max_pct"] == pytest.approx(2.0)
    # 0.5% of 100 USD is half a dollar: under the smallest lot, which is traded while it risks at most 10% ...
    small = lots.risk_walk(t, 0.5, 100.0)
    assert (small["taken"], small["lot_max"]) == (2, 0.01) and small["risk_max_pct"] == pytest.approx(1.0101, abs=1e-3)
    # ... and refused without that allowance
    none = lots.risk_walk(t, 0.5, 100.0, cap=0.0)
    assert (none["taken"], none["refused"], none["end"]) == (0, 2, 100.0)
    assert lots.cell(none) == "no trade taken"
    # a worst open loss that reaches the balance ends this account as it ends the other
    gone = lots.risk_walk(per_lot([-100.0], [10_000.0]), 2.0, 100.0)
    assert (gone["gone"], gone["end"]) == (1, 0.0)


def test_the_scalper_is_e6s_own_setting_of_the_stored_lab_trades(tmp_path, monkeypatch):
    mine = {"rule": "pullback", "rr": 1.0, "hold_min": 60, "tf": "M5"}
    other = {"rule": "burst", "rr": 1.0, "hold_min": 60, "tf": "M5"}
    rows = []
    for key, net in ((mine, 48.0), (other, -20.0), ({**mine, "hold_min": 30}, 7.0), (mine, -53.12)):
        rows.append(
            {
                "close_time": pd.Timestamp("2023-02-01 13:15", tz="UTC") + pd.Timedelta(hours=len(rows)),
                "open_price": 1.08935,
                "stop_dist": 0.00064,
                "volume": 0.8,
                "net": net,
                "r_net": net / 51.2,
                "mae_r": 0.3,
                "close_reason": "tp" if net > 0 else "sl",
                "key": json.dumps(key, sort_keys=True),
            }
        )
    file = tmp_path / "overlap_scalp-EURUSD.parquet"
    pd.DataFrame(rows).to_parquet(file)
    monkeypatch.setattr(lots, "LAB_SCALPER", file)
    t = lots.scalper()
    assert list(t["net"]) == pytest.approx([60.0, -66.4])  # 48 / 0.8 and -53.12 / 0.8: the two of E6's setting
    assert list(t["stop_pips"]) == pytest.approx([6.4, 6.4])
    monkeypatch.setattr(lots, "LAB_SCALPER", tmp_path / "missing.parquet")
    assert lots.scalper().empty


def test_how_far_the_price_moves_against_a_position_in_the_minutes_that_follow():
    """Five one-minute bars around 1.1000: the third spikes 6 pips up, the fifth falls 3 pips."""
    bars = pd.DataFrame(
        {
            "high": [1.1001, 1.1001, 1.1006, 1.1001, 1.1000],
            "low": [1.0999, 1.0999, 1.1000, 1.0999, 1.0997],
            "close": [1.1000, 1.1000, 1.1000, 1.1000, 1.0998],
        },
        index=pd.date_range("2026-06-01 17:00", periods=5, freq="1min", tz="UTC"),
    )
    # 5 pips within the next bar: only from the second bar, and only against a sell
    assert list(lots.adverse(bars, 1, 5.0)) == [0.0, 0.5, 0.0, 0.0, 0.0]
    # within the next two bars the first bar sees the spike too; nothing falls 5 pips
    assert list(lots.adverse(bars, 2, 5.0)) == [0.5, 0.5, 0.0, 0.0, 0.0]
    # 3 pips: the spike against a sell from bars 1 and 2, the fall against a buy from bars 3 and 4 (within 2)
    assert list(lots.adverse(bars, 2, 3.0)) == [0.5, 0.5, 0.5, 0.5, 0.0]
    assert lots.adverse(bars, 2, 5.0).mean() * 100 == pytest.approx(20.0)


def test_the_report_names_every_table(monkeypatch):
    t = lots.from_journal(journal())
    empty = t.iloc[:0]
    data = {
        "E1L": {"choose": t, "holdout": t},
        "E2": {"choose": empty, "holdout": empty},
        "E3": {"choose": empty, "holdout": empty},
        "E1L + E2 + E3": {"choose": t, "holdout": t},
        "E6 (research lab)": {"choose": t},
    }
    monkeypatch.setattr(lots, "sets", lambda: data)
    monkeypatch.setattr(lots, "moves", lambda: None)
    text = lots.report()
    for heading in ("## The trades", "## What one loss costs", "## The balance a lot needs", "## A risk % a trade"):
        assert heading in text
    assert "| E2 | choosing, 2023-01 to 2025-10 | not found |" in text
    assert "| 1 | 100 USD | 200 USD | 100 USD |" in text  # one loss at 1 lot: the median stop and the largest
    assert text.count("| 0.01 |") == 5 and "Margin is counted at 1:2000" in text
