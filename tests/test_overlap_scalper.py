"""Engine E6, the scalper (PRD 7.2 E6, section 16 B34-B37), on gold and BTCUSD, part of the one EA since B36.

It has no reference in trading_bot. Instead:
  - the Python mirror (tools/mirror/engines.py OverlapScalper, the MQL5's twin) and the research class written
    apart from it (tools/research/strategies.py OverlapScalp) take the same trades on recorded gold and BTCUSD bars,
    in both Hours modes (Always, the default since B37, and Overlap);
  - the MQL5 engine matches the mirror's decisions bar for bar (Test_All, parity suite, from the fixture checked
    here to be current);
  - there is one EA: no owner build; E6 ships off, and the shipped presets carry it off.
"""

from __future__ import annotations

import gzip
import re
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from tools import package as pk
from tools.mirror import engines as me
from tools.mirror import indicators as ind
from tools.pairs import SPECS
from tools.parity.reference import reference_available
from tools.presets import default_inputs
from tools.tester.run import read_set, write_set_file

ROOT = Path(__file__).resolve().parents[1]
MQL = ROOT / "mql5"
FIXTURE = ROOT / "tests" / "fixtures" / "parity"
LONDON = ZoneInfo("Europe/London")
SYMBOLS = ("XAUUSD", "BTCUSD")  # E6's default Symbols


def recorded_bars(symbol: str = "XAUUSD") -> pd.DataFrame:
    with gzip.open(FIXTURE / f"{symbol}-M5-bars.csv.gz", "rt") as f:
        return pd.read_csv(f)


def ctx_of(b: pd.DataFrame) -> ind.BarCtx:
    return ind.BarCtx(
        300,
        b["time_utc"].astype(int).tolist(),
        b["open"].tolist(),
        b["high"].tolist(),
        b["low"].tolist(),
        b["close"].tolist(),
        b["spread"].astype(int).tolist(),
    )


def decisions(
    b: pd.DataFrame, params: me.ScalpParams, start: int = 0, symbol: str = "XAUUSD"
) -> dict[int, me.Decision]:
    x = ctx_of(b)
    e = me.OverlapScalper(params)
    e.prepare(x)
    digits, point = SPECS[symbol]
    spec = me.Spec(symbol, symbol, digits, point)
    return {i: e.evaluate(x, i, me.bar_tick(x, i, spec), spec) for i in range(start, x.n) if e.wants(x.t[i])}


def e6_inputs() -> dict[str, str]:
    text = (MQL / "Include" / "Neke" / "EngineInputs.mqh").read_text()
    return dict(re.findall(r"^input\s+\S+\s+(E6_\w+)\s*=\s*([^;]+);", text, flags=re.M))


# ----------------------------------------------------------------------------- the rule


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_the_fixture_is_the_mirrors_current_decisions(symbol):
    """The MQL5 parity suite reads this file: it must be what the mirror decides now, with the default inputs."""
    with gzip.open(FIXTURE / f"overlap_scalper-{symbol}-expected.csv.gz", "rt") as f:
        expected = pd.read_csv(f, keep_default_na=False)
    b = recorded_bars(symbol)
    got = decisions(b, me.ScalpParams(), symbol=symbol)
    t = b["time_utc"].astype(int).tolist()
    signals = expected[expected["signal"] == 1]
    assert len(signals) > 300
    for _, row in signals.iterrows():
        d = got[t.index(int(row["time_utc"]))]
        assert d.has_signal and me.side_name(d.side) == row["side"]
        assert (d.entry, d.sl, d.tp, d.expires) == (
            float(row["entry"]),
            float(row["sl"]),
            float(row["tp"]),
            int(row["expires_utc"]),
        )
    opens = {int(v) for v in signals["time_utc"]}
    first = int(expected["time_utc"].iloc[0])
    assert {x for i, x in enumerate(t) if i in got and got[i].has_signal and x >= first} == opens


OVERLAP = me.ScalpParams(hours=me.SCALP_OVERLAP)


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_with_hours_overlap_every_signal_is_in_the_overlap_on_a_weekday_and_out_by_london_close(symbol):
    b = recorded_bars(symbol)
    t = b["time_utc"].astype(int).tolist()
    _, point = SPECS[symbol]
    n = 0
    weekend_bars = 0
    for i, d in decisions(b, OVERLAP, symbol=symbol).items():
        if not d.has_signal:
            continue
        n += 1
        close = datetime.fromtimestamp(t[i] + 300, UTC)
        local = close.astimezone(LONDON)
        assert (13, 0) < (local.hour, local.minute) <= (15, 45), local
        assert local.weekday() < 5, local  # the overlap is Monday to Friday (PRD 16 B35)
        out = datetime.fromtimestamp(d.expires, UTC)
        london_close = local.replace(hour=16, minute=0, second=0)
        assert out <= london_close and (out - close).total_seconds() <= 60 * 60
        assert out == min(london_close, close + pd.Timedelta(minutes=60))
        stop_atr = float(re.search(r"stop ([\d.]+) ATR", d.reason).group(1))
        assert 0.45 <= stop_atr <= 2.05
        risk = (d.entry - d.sl) * d.side
        assert risk > 0 and abs(d.tp - (d.entry + d.side * 1.0 * risk)) <= 2 * point  # target 1R
    assert n > 300
    e = me.OverlapScalper(OVERLAP)
    for x in t:
        local = datetime.fromtimestamp(x + 300, UTC).astimezone(LONDON)
        if local.weekday() >= 5 and (13, 0) < (local.hour, local.minute) <= (15, 45):
            weekend_bars += 1
            assert not e.wants(x), local
    assert weekend_bars > 1000 if symbol == "BTCUSD" else weekend_bars == 0  # BTCUSD trades at weekends


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_with_hours_always_it_scalps_every_hour_and_every_day_and_is_out_within_60_minutes(symbol):
    """The default since B37: every bar is looked at (BTCUSD at weekends too); the only time exit is MaxHoldMinutes."""
    b = recorded_bars(symbol)
    t = b["time_utc"].astype(int).tolist()
    e = me.OverlapScalper(me.ScalpParams())
    assert me.ScalpParams().hours == me.SCALP_ALWAYS and all(e.wants(x) for x in t)
    hours, days, n = set(), set(), 0
    for i, d in decisions(b, me.ScalpParams(), symbol=symbol).items():
        if not d.has_signal:
            continue
        n += 1
        close = t[i] + 300
        assert d.expires == close + 60 * 60, i
        local = datetime.fromtimestamp(close, UTC)
        hours.add(local.hour)
        days.add(local.weekday())
    overlap_signals = sum(d.has_signal for d in decisions(b, OVERLAP, symbol=symbol).values())
    assert n > 3 * overlap_signals and len(hours) == 24
    assert days == set(range(7)) if symbol == "BTCUSD" else days <= set(range(7))


@pytest.mark.parametrize("rule", [me.SCALP_PULLBACK, me.SCALP_BURST])
def test_no_decision_depends_on_a_later_bar(rule):
    b = recorded_bars().iloc[:6000]
    full = decisions(b, me.ScalpParams(rule=rule), start=1000)
    for cut in (2500, 4100, 5500):
        part = decisions(b.iloc[:cut], me.ScalpParams(rule=rule), start=1000)
        for i, d in part.items():
            f = full[i]
            assert (d.has_signal, d.side, d.sl, d.tp, d.expires, d.reason) == (
                f.has_signal,
                f.side,
                f.sl,
                f.tp,
                f.expires,
                f.reason,
            ), (rule, cut, i)


@pytest.mark.skipif(not reference_available(), reason="needs the old bot (the research class runs on its backtester)")
@pytest.mark.parametrize("hours", ["always", "overlap"])
@pytest.mark.parametrize("symbol", SYMBOLS)
@pytest.mark.parametrize("rule", ["pullback", "burst"])
def test_the_mirror_and_the_research_class_take_the_same_trades(rule, symbol, hours):
    """Written apart (one per bar as the MQL5 is, one vectorised for the backtester): the same setups and stops on
    the recorded gold and BTCUSD bars (BTCUSD's include weekends)."""
    from tools.research import strategies as st

    b = recorded_bars(symbol)
    digits, _ = SPECS[symbol]
    frame = b.set_index(pd.to_datetime(b["time_utc"], unit="s", utc=True))[["open", "high", "low", "close", "spread"]]
    setups = st.scalp_setups(frame, st.ScalpParams("overlap_scalp", rule=rule, hours=hours))
    mp = me.ScalpParams(
        rule=me.SCALP_PULLBACK if rule == "pullback" else me.SCALP_BURST,
        hours=me.SCALP_ALWAYS if hours == "always" else me.SCALP_OVERLAP,
    )
    got = decisions(b, mp, symbol=symbol)
    late = ("spread", "SL inside", "price beyond", "after the time")  # checked after the setup, in both
    signals = 0
    for i in range(len(b)):
        side = int(setups["side"].iloc[i])
        d = got.get(i)
        if d is not None and d.has_signal:
            signals += 1
            assert side == d.side, i
            assert me.nk_round(float(setups["level"].iloc[i]), digits) == d.sl, i
        else:
            assert side == 0 or (d is not None and d.reason.startswith(late)), (i, side, d and d.reason)
    assert signals > 300


def test_the_inputs_default_to_the_mirror_and_the_lab_choice():
    """E6's defaults are the setting the lab chose on gold (pullback, 1R, out within 60 minutes), on gold and
    BTCUSD (PRD 16 B35), at every hour (B37)."""
    d = e6_inputs()
    p = me.ScalpParams()
    assert d["E6_Enable"] == "false" and d["E6_Symbols"] == '"XAUUSD,BTCUSD"' and d["E6_Timeframe"] == "PERIOD_M5"
    assert d["E6_Rule"] == "NK_SCALP_PULLBACK" and p.rule == me.SCALP_PULLBACK
    assert d["E6_Hours"] == "NK_SCALP_ALWAYS" and p.hours == me.SCALP_ALWAYS
    assert d["E6_Tz"] == "NK_TZ_LONDON"
    assert (d["E6_SessionStart"], d["E6_EntryEnd"], d["E6_ExitTime"]) == ('"13:00"', '"15:45"', '"16:00"')
    assert (p.session_start, p.entry_end, p.exit_time) == (780, 945, 960)
    pairs = {
        "EmaFast": p.ema_fast,
        "EmaSlow": p.ema_slow,
        "PullbackBars": p.pullback_bars,
        "TouchAtr": p.touch_atr,
        "SlBufferAtr": p.sl_buffer_atr,
        "BurstRangeAtr": p.burst_range_atr,
        "BurstBodyFrac": p.burst_body_frac,
        "BurstCloseFrac": p.burst_close_frac,
        "MinStopAtr": p.min_stop_atr,
        "MaxStopAtr": p.max_stop_atr,
        "RR": p.rr,
        "MaxHoldMinutes": p.max_hold_minutes,
        "MaxSpreadStopFrac": p.max_spread_stop_frac,
    }
    for name, value in pairs.items():
        assert float(d[f"E6_{name}"]) == value, name
    assert int(d["E6_TradesPerDay"]) == 4 and int(d["E6_Magic"]) == 270106 and int(d["E6_AtrPeriod"]) == 14
    for name in ("BreakevenAtR", "TrailAtrMult", "TrailAfterR", "PartialTpR", "MinStepR", "StaleAfterBars"):
        assert float(d[f"E6_{name}"]) == 0.0, name  # optional exits default to off
    if reference_available():
        from tools.research import lab

        chosen = lab.GRIDS["overlap_scalp"][lab.OWNER_SETTING["overlap_scalp"]]
        assert (chosen.rule, chosen.rr, chosen.hold_min, chosen.per_day) == ("pullback", p.rr, p.max_hold_minutes, 4)
        always = lab.GRIDS["scalp_always"][lab.OWNER_SETTING["scalp_always"]]
        assert (always.rule, always.rr, always.hold_min, always.hours) == (
            "pullback",
            p.rr,
            p.max_hold_minutes,
            "always",
        )


# ----------------------------------------------------------------------------- one EA for everyone (B36)


def test_there_is_one_ea_with_e6_in_it_and_no_owner_build():
    assert not (MQL / "Experts" / "Neke" / "NeketraderEA_Owner.mq5").exists()
    assert not (MQL / "Include" / "Neke" / "EngineInputsOwner.mqh").exists()
    for p in MQL.rglob("*.mq*"):
        assert "NEKE_OWNER_BUILD" not in p.read_text(), p
    inputs = (MQL / "Include" / "Neke" / "EngineInputs.mqh").read_text()
    assert '#include "Engines\\OverlapScalper.mqh"' in inputs and "const int slots = 8;" in inputs  # E7, E8: B55
    assert "enabled[5] = E6_Enable;" in inputs and "lists[5] = E6_Symbols;" in inputs
    assert 'if(code == "E6")\n      return(NkMakeE6());' in inputs
    types = (MQL / "Include" / "Neke" / "Types.mqh").read_text()
    assert re.search(r"^#define NK_MAX_PAIRS\s+24\b", types, flags=re.M) and types.count("#define NK_MAX_PAIRS") == 1


def test_the_shipped_presets_carry_e6_off_with_the_eas_defaults(tmp_path):
    """No preset ships an engine on unless it passed the gate (E6 failed it); the packager still refuses one."""
    defaults = default_inputs()
    assert defaults["E6_Enable"] == "false" and defaults["E6_Hours"] == 0
    for preset in (MQL / "Presets" / "Neke").glob("*.set"):
        v = read_set(preset)
        assert v["E6_Enable"] == "false" and v["E6_Symbols"] == "XAUUSD,BTCUSD" and v["E6_Hours"] == "0", preset
    pk.check_presets(sorted((MQL / "Presets" / "Neke").glob("*.set")))
    on = tmp_path / "exness-e6-on.set"
    write_set_file(on, {"E1U_Enable": "false", "E6_Enable": "true"})
    with pytest.raises(pk.PackageError, match="E6_Enable"):
        pk.check_presets([on])
    other = tmp_path / "NeketraderEA_Market.ex5"
    other.write_bytes(b"compiled")
    with pytest.raises(pk.PackageError, match="only the customer EA"):
        pk.assemble(other, [], tmp_path, pk.Licence("abcd", "https://x.test"), "1.0.0", tmp_path / "dist")
    assert pk.EA_BUILT.name == "NeketraderEA.ex5" and pk.EA_SOURCE.name == "NeketraderEA.mq5"
    names = {p.name for p in pk.sources()}
    assert "OverlapScalper.mqh" in names and "EngineInputs.mqh" in names  # E6 is a source of the customer EA
