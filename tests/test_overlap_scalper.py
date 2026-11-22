"""Engine E6, the owner build's overlap scalper (PRD 7.2 E6, section 16 B34, B35), on gold and BTCUSD.

It has no reference in trading_bot. Instead:
  - the Python mirror (tools/mirror/engines.py OverlapScalper, the MQL5's twin) and the research class written
    apart from it (tools/research/strategies.py OverlapScalp) take the same trades on recorded gold and BTCUSD bars;
  - the MQL5 engine matches the mirror's decisions bar for bar (Test_All, parity suite, from the fixture checked
    here to be current);
  - the owner build never reaches a customer: no E6 input in the customer EA, its presets or its package.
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
from tools.tester.run import write_set_file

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


def owner_inputs() -> dict[str, str]:
    text = (MQL / "Include" / "Neke" / "EngineInputsOwner.mqh").read_text()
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


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_every_signal_is_in_the_overlap_on_a_weekday_and_out_by_london_close(symbol):
    b = recorded_bars(symbol)
    t = b["time_utc"].astype(int).tolist()
    _, point = SPECS[symbol]
    n = 0
    weekend_bars = 0
    for i, d in decisions(b, me.ScalpParams(), symbol=symbol).items():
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
    e = me.OverlapScalper(me.ScalpParams())
    for x in t:
        local = datetime.fromtimestamp(x + 300, UTC).astimezone(LONDON)
        if local.weekday() >= 5 and (13, 0) < (local.hour, local.minute) <= (15, 45):
            weekend_bars += 1
            assert not e.wants(x), local
    assert weekend_bars > 1000 if symbol == "BTCUSD" else weekend_bars == 0  # BTCUSD trades at weekends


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
@pytest.mark.parametrize("symbol", SYMBOLS)
@pytest.mark.parametrize("rule", ["pullback", "burst"])
def test_the_mirror_and_the_research_class_take_the_same_trades(rule, symbol):
    """Written apart (one per bar as the MQL5 is, one vectorised for the backtester): the same setups and stops on
    the recorded gold and BTCUSD bars (BTCUSD's include weekends)."""
    from tools.research import strategies as st

    b = recorded_bars(symbol)
    digits, _ = SPECS[symbol]
    frame = b.set_index(pd.to_datetime(b["time_utc"], unit="s", utc=True))[["open", "high", "low", "close", "spread"]]
    setups = st.scalp_setups(frame, st.ScalpParams("overlap_scalp", rule=rule))
    mp = me.ScalpParams(rule=me.SCALP_PULLBACK if rule == "pullback" else me.SCALP_BURST)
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
    BTCUSD (PRD 16 B35)."""
    d = owner_inputs()
    p = me.ScalpParams()
    assert d["E6_Enable"] == "false" and d["E6_Symbols"] == '"XAUUSD,BTCUSD"' and d["E6_Timeframe"] == "PERIOD_M5"
    assert d["E6_Rule"] == "NK_SCALP_PULLBACK" and p.rule == me.SCALP_PULLBACK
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


# ----------------------------------------------------------------------------- never shipped


def test_only_the_owner_build_and_the_tests_define_the_owner_flag():
    defines = {
        p.relative_to(MQL).as_posix()
        for p in MQL.rglob("*.mq*")
        if re.search(r"^\s*#define\s+NEKE_OWNER_BUILD\b", p.read_text(), flags=re.M)
    }
    assert defines == {
        "Experts/Neke/NeketraderEA_Owner.mq5",
        "Scripts/Neke/Test_All.mq5",
        "Scripts/Neke/Test_Parity.mq5",
    }
    inputs = MQL / "Include" / "Neke" / "EngineInputs.mqh"
    text = inputs.read_text()
    assert re.search(r'#ifdef NEKE_OWNER_BUILD\s*\n#include "EngineInputsOwner.mqh"\s*\n#endif', text)
    assert "E6_" not in re.sub(r"#ifdef NEKE_OWNER_BUILD.*?#endif", "", text, flags=re.S)
    for p in [*MQL.rglob("*.mq5"), *(MQL / "Include").rglob("*.mqh")]:
        if p.name in ("EngineInputsOwner.mqh", "EngineInputs.mqh") or "Scripts" in p.parts:
            continue
        assert not re.search(r"\bE6_\w+", p.read_text()), p
        assert "NkMakeE6" not in p.read_text(), p


def test_the_customer_presets_and_package_never_carry_e6(tmp_path):
    assert not [k for k in default_inputs() if k.startswith("E6_")]
    for preset in (MQL / "Presets" / "Neke").glob("*.set"):
        assert "E6_" not in preset.read_text(encoding="utf-16", errors="ignore") + preset.read_bytes().decode(
            "latin-1"
        ), preset
    owner = tmp_path / "exness-owner.set"
    write_set_file(owner, {"E1U_Enable": "false", "E6_Enable": "false"})
    with pytest.raises(pk.PackageError, match="E6_"):
        pk.check_presets([owner])
    ex5 = tmp_path / "NeketraderEA_Owner.ex5"
    ex5.write_bytes(b"compiled")
    with pytest.raises(pk.PackageError, match="only the customer EA"):
        pk.assemble(ex5, [], tmp_path, pk.Licence("abcd", "https://x.test"), "1.0.0", tmp_path / "dist")
    assert pk.EA_BUILT.name == "NeketraderEA.ex5" and pk.EA_SOURCE.name == "NeketraderEA.mq5"


def test_only_the_owner_build_allows_18_pairs():
    """The owner's preset runs 15 engine-symbol pairs; E6 on two symbols makes 17 (PRD 16 B35). The customer EA
    keeps 16."""
    types = (MQL / "Include" / "Neke" / "Types.mqh").read_text()
    assert re.search(
        r"#ifdef NEKE_OWNER_BUILD\s*\n#define NK_MAX_PAIRS\s+18\b.*?\n#else\s*\n#define NK_MAX_PAIRS\s+16\b.*?\n#endif",
        types,
    )
    assert types.count("#define NK_MAX_PAIRS") == 2


def test_the_owner_only_files_do_not_make_the_customer_ea_stale():
    """They are compiled into the owner build only, so the packager's freshness check leaves them out."""
    include = MQL / "Include" / "Neke"
    names = {p.name for p in pk.sources()}
    assert not names & set(pk.OWNER_ONLY_SOURCES) and "Types.mqh" in names and "EngineInputs.mqh" in names
    for p in [*MQL.rglob("*.mq5"), *include.rglob("*.mqh")]:
        text = p.read_text()
        if re.search(r'#include\s+"[^"]*OverlapScalper\.mqh"', text):
            assert p.name == "EngineInputsOwner.mqh", p
        if re.search(r'#include\s+"[^"]*EngineInputsOwner\.mqh"', text):
            assert p.name == "EngineInputs.mqh", p
