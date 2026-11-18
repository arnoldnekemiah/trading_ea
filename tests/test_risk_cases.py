"""PRD 9.1, risk: the mirror of Risk.mqh against a table of cases whose expected values were computed by the
reference (bot/risk.py) and recorded in tests/fixtures/risk_cases.json: sizes, the loss-limit arithmetic with
deposits and unknown entry equities mixed in, adaptive risk, and the checks before an order. Risk.mqh itself
runs the same table in Test_Risk.mq5."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.mirror import risk as rk

CASES = json.loads((Path(__file__).parent / "fixtures" / "risk_cases.json").read_text())


def spec_of(data: dict, max_spread: float = 0.0) -> rk.Spec:
    return rk.Spec(
        name=data["name"],
        base=data["base"],
        digits=data["digits"],
        point=data["point"],
        tick_size=data["tick_size"],
        tick_value=data["tick_value"],
        vol_min=data["vol_min"],
        vol_max=data["vol_max"],
        vol_step=data["vol_step"],
        max_spread_points=max_spread,
        crypto=bool(data.get("crypto")),
    )


@pytest.mark.parametrize("i", range(len(CASES["size"])))
def test_position_size(i):
    c = CASES["size"][i]
    got = rk.size_position(
        c["equity"], c["risk_pct"], c["entry"], c["sl"], spec_of(c["spec"]), c["loss_per_lot"], c["min_lot_cap"]
    )
    kind = 0 if (got.volume > 0 and not got.reason) else (1 if got.volume > 0 else 2)
    assert got.volume == pytest.approx(c["volume"], abs=1e-9), c
    assert kind == c["kind"], (c, got)
    if c["kind"] != 2 or c["risk_amount"] > 0:
        assert got.risk_amount == pytest.approx(c["risk_amount"], abs=1e-5), c


def test_a_size_is_never_rounded_up():
    spec = spec_of(CASES["size"][0]["spec"])
    assert rk.floor_to_step(0.0299999, 0.01) == 0.02 and rk.floor_to_step(0.03, 0.01) == 0.03
    assert rk.floor_to_step(0.49999999999, 0.1) == 0.5  # float noise only
    assert rk.floor_to_step(0.4999, 0.1) == 0.4
    assert rk.size_position(10_000, 0.5, 2650.0, 2640.0, spec, 0.0, 0.0).volume == 0.05


@pytest.mark.parametrize("i", range(len(CASES["bot_result"])))
def test_the_eas_own_result_in_money_and_percent(i):
    c = CASES["bot_result"][i]
    got = rk.bot_result(
        [tuple(r) for r in c["closed"]], [tuple(r) for r in c["open"]], c["equity"], c["day"], c["peak_since"]
    )
    assert got == pytest.approx(tuple(c["expected"]), abs=1e-4), c


def test_a_deposit_or_a_manual_trade_never_trips_a_loss_limit():
    """Each trade counts in % of the equity it was sized on: the same trades give the same % whatever the
    account's equity is now."""
    closed = [(100, -50.0, 10_000.0), (200, -150.0, 9_950.0)]
    small = rk.bot_result(closed, [], 9_800.0, 0, 0)
    after_deposit = rk.bot_result(closed, [], 59_800.0, 0, 0)
    after_manual_loss = rk.bot_result(closed, [], 4_000.0, 0, 0)
    assert small[2] == after_deposit[2] == after_manual_loss[2] and small[3] == after_deposit[3]
    assert small[2] == pytest.approx(-2.0, abs=0.01)


@pytest.mark.parametrize("i", range(len(CASES["effective"])))
def test_adaptive_risk(i):
    c = CASES["effective"][i]
    cfg = rk.RiskConfig(
        dd_steps=[tuple(s) for s in c["dd_steps"]],
        high_vol_atr_ratio=c["high_vol_atr_ratio"],
        high_vol_multiplier=c["high_vol_multiplier"],
    )
    assert rk.effective_risk_pct(c["base"], c["drawdown_pct"], c["atr_ratio"], cfg) == pytest.approx(c["expected"])


@pytest.mark.parametrize("i", range(len(CASES["check"])))
def test_the_checks_before_an_order(i):
    c = CASES["check"][i]
    g, s = c["cfg"], c["state"]
    cfg = rk.RiskConfig(
        risk_per_trade_pct=g["risk_per_trade_pct"],
        max_daily_loss_pct=g["max_daily_loss_pct"],
        max_drawdown_pct=g["max_drawdown_pct"],
        max_weekly_loss_pct=g["max_weekly_loss_pct"],
        max_open_total=g["max_open_total"],
        max_open_per_symbol=g["max_open_per_symbol"],
        max_trades_per_symbol_per_day=g["max_trades_per_symbol_per_day"],
        min_lot_max_risk_pct=g["min_lot_max_risk_pct"],
        max_open_risk_pct=g["max_open_risk_pct"],
        max_same_currency_direction=g["max_same_currency_direction"],
        news_enabled=g["news_enabled"],
        dd_steps=[tuple(x) for x in g["dd_steps"]],
        high_vol_atr_ratio=g["high_vol_atr_ratio"],
        high_vol_multiplier=g["high_vol_multiplier"],
    )
    state = rk.AccountState(
        equity=c["equity"],
        day_pct=s["day_pct"],
        drawdown_pct=s["drawdown_pct"],
        week_pct=s["week_pct"],
        open_total=s["open_total"],
        open_on_symbol=s["open_on_symbol"],
        trades_today=s["trades_today"],
        open_risk_pct=s["open_risk_pct"],
        open_bases=[b for b, _ in s["open"]],
        open_sides=[sd for _, sd in s["open"]],
    )
    verdict, reason, volume, risk_pct = rk.check_entry(
        c["spec"]["base"],
        c["side"],
        c["entry"],
        c["sl"],
        c["expires"],
        c["atr_ratio"],
        spec_of(c["spec"], c["max_spread"]),
        c["bid"],
        c["ask"],
        cfg,
        state,
        c["now"],
        sorted(tuple(e) for e in c["news"]),
        c["loss_per_lot"],
    )
    want = c["expected"]
    assert verdict == want["verdict"], (c["intent"], reason, want["reference_reason"])
    assert volume == pytest.approx(want["volume"], abs=1e-9), (c["intent"], reason)
    if verdict == rk.ALLOW:
        assert risk_pct == pytest.approx(want["risk_pct"], abs=1e-6)
    assert CASES["check_keywords"][c["intent"]] in reason, (c["intent"], reason)


def test_every_check_of_the_prd_has_a_case():
    intents = {c["intent"] for c in CASES["check"]}
    assert intents == set(CASES["check_keywords"])
    assert {c["expected"]["verdict"] for c in CASES["check"]} == {"allow", "block", "force_off"}
