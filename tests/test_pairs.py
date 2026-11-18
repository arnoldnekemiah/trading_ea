"""PRD section 16 B29: the engines' built-in per-pair settings are what trading_bot used, and the MQL5 include
the EA is compiled with is generated from that table."""

from __future__ import annotations

import json

import pytest

from tools import pairs


def test_the_generated_include_is_up_to_date():
    rows = json.loads(pairs.TABLE.read_text())
    assert pairs.TARGET.read_text() == pairs.render(rows)


def test_the_table_covers_the_pairs_trading_bot_traded():
    rows = json.loads(pairs.TABLE.read_text())
    got = {(r["slot"], r["symbol"]) for r in rows}
    assert got == {(slot, symbol) for slot, symbol, _ in pairs.ENTRIES}
    assert {r["symbol"] for r in rows} <= {"XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "BTCUSD"}
    crypto = {r["symbol"] for r in rows if r["symbol"].startswith("BTC")}
    assert crypto == {"BTCUSD"} and {r["slot"] for r in rows if r["symbol"] == "BTCUSD"} == {"E1U"}
    live = [r for r in rows if r["source"] == "yaml"]
    assert [(r["slot"], r["symbol"]) for r in live] == [("E5", "USDJPY")]  # what trading_bot ran live


@pytest.mark.reference
def test_the_table_is_what_the_reference_resolves_today():
    assert json.loads(pairs.TABLE.read_text()) == pairs.resolve()
