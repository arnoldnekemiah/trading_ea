"""PRD 16 B55: engines E7 (the noise area) and E8 (the index dip) on US index CFDs.

They have no reference in trading_bot. Instead, as for E6:
  - the Python mirror (tools/mirror/engines.py NoiseArea, IndexDip; the MQL5's twins) takes the trades of the
    research code that judged the rules in B53 (tools/research/index_intraday.py noise_area,
    tools/research/daily_rules.py dip_trades), on the broker's own bars;
  - the MQL5 engines match the mirror's decisions bar for bar (Test_All, parity suite, from the fixtures written by
    `python -m tools.fixtures index`);
  - both ship off, in no preset switched on.
The tests on the broker's bars need the local store (tools/research/store.py) and are skipped without it.
"""

from __future__ import annotations

import gzip
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools.mirror import clock as ck
from tools.mirror import engines as me
from tools.mirror import indicators as ind
from tools.presets import default_inputs
from tools.research import daily_rules as k2
from tools.research import index_intraday as k1
from tools.research import store

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "parity"
HAVE_USTEC = store.have("USTECm")
NEEDS_STORE = pytest.mark.skipif(not HAVE_USTEC, reason="needs the broker's index bars (tools/research/store.py)")


def ctx_of(b: pd.DataFrame, tf_s: int, point: float = 0.01) -> ind.BarCtx:
    """A bar frame with UTC open times in `time_utc` (Unix seconds) -> the mirror's bar context."""
    x = ind.BarCtx(
        tf_s,
        b["time_utc"].astype(int).tolist(),
        b["open"].tolist(),
        b["high"].tolist(),
        b["low"].tolist(),
        b["close"].tolist(),
        b["spread"].astype(int).tolist(),
    )
    x.v = b["tick_volume"].astype(float).tolist()
    x.point = point
    return x


def frame_of(bars: pd.DataFrame) -> pd.DataFrame:
    out = bars[["open", "high", "low", "close", "spread", "tick_volume"]].copy()
    out.insert(0, "time_utc", store.seconds(bars.index))
    return out.reset_index(drop=True)


def hourly(bars: pd.DataFrame) -> pd.DataFrame:
    """One-minute bars -> H1 bars as the server builds them: the hour's first open, highest high, lowest low, last
    close, total tick volume, and the last minute's spread."""
    agg = bars.resample("1h", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "spread": "last", "tick_volume": "sum"}
    )
    return agg.dropna(subset=["open"])


# ----------------------------------------------------------------------------- the clock of the two engines


def test_e7_looks_at_the_half_hours_of_the_new_york_session():
    e = me.NoiseArea()
    winter = ck.date(2026, 12, 7)  # a Monday, New York = UTC - 5
    looks = [m for m in range(0, 24 * 60) if e.wants(winter + m * 60 - 60)]
    assert looks[0] == 15 * 60 and looks[-1] == 20 * 60 + 30 and len(looks) == 12  # 10:00 to 15:30 New York
    summer = ck.date(2026, 7, 6)  # New York = UTC - 4
    assert e.wants(summer + 14 * 3600 - 60) and not e.wants(summer + 15 * 3600 - 60 + 15 * 60)
    assert not e.wants(ck.date(2026, 12, 5) + 15 * 3600 - 60)  # a Saturday


def test_e8_decides_at_the_bar_that_ends_at_16_00_new_york():
    e = me.IndexDip()
    assert e.wants(ck.date(2026, 12, 7) + 20 * 3600)  # 20:00-21:00 UTC in winter
    assert e.wants(ck.date(2026, 7, 6) + 19 * 3600)  # 19:00-20:00 UTC in summer
    assert not e.wants(ck.date(2026, 12, 7) + 19 * 3600)
    assert not e.wants(ck.date(2026, 12, 6) + 20 * 3600)  # a Sunday


# ----------------------------------------------------------------------------- E8 against its research code


def test_e8_replays_the_dip_rule_as_the_research_does_on_a_random_walk():
    """A seeded random walk with a drift, one H1 bar a day at 16:00 New York: the mirror opens and leaves where
    B53's own code does, stops included."""
    rng = np.random.default_rng(7)
    n = 1500
    closes = 100.0 * np.cumprod(1.0 + 0.0004 + 0.012 * rng.standard_normal(n))
    lows = closes * (1.0 - 0.006 * np.abs(rng.standard_normal(n)))
    t0, day, times = ck.date(2019, 1, 7), 0, []
    for _ in range(n):
        while ck.day_of_week(t0 + day * ck.DAY_S) in (0, 6):
            day += 1
        d = t0 + day * ck.DAY_S
        times.append(ck.local_to_utc(d + 15 * 3600, ck.TZ_NEWYORK))  # the bar 15:00-16:00 New York
        day += 1
    b = pd.DataFrame({"time_utc": times, "open": closes, "high": closes, "low": lows, "close": closes,
                      "spread": 20, "tick_volume": 100})  # fmt: skip
    x = ctx_of(b, 3600)
    me.IndexDip().prepare(x)
    index = pd.to_datetime(times, unit="s")
    t = k2.dip_trades(pd.Series(closes, index=index), low=pd.Series(lows, index=index), stop_mult=3.0, cost=0.0)
    assert len(t) > 20 and (t["exit_kind"] == "stop").any() and (t["exit_kind"] == "exit").any()
    assert [index[k] for k in range(x.n) if x.dc_opens[k]] == t["day"].tolist()
    assert [index[k] for k in range(x.n) if x.dc_why[k] == me.DIP_EXITS] == t["out"].tolist()


def daily_utc(index: pd.DatetimeIndex) -> list[int]:
    """A daily series' dates -> the UTC instant of 16:00 New York on each."""
    return [int(ck.local_to_utc(int(d.value // 10**9) + 16 * 3600, ck.TZ_NEWYORK)) for d in index]


@NEEDS_STORE
@pytest.mark.parametrize("symbol", ["USTECm", "US500m"])
def test_e8_takes_the_research_trades_on_the_brokers_bars(symbol):
    """B55 defines a day's close as the H1 bar that ends at 16:00 New York; B53's research took the last minute of
    each full session. They are the same closes on every day but one: on 2021-12-31 the broker's bars stop at 14:58
    New York, and the research kept the day (329 of its minutes). On E8's own closes the research code and the
    mirror take the same trades, stops and exits included; on the research's closes, too, but for that day's
    effect, which is stated below."""
    bars, _ = store.load(symbol)
    h1 = frame_of(hourly(bars))
    x = ctx_of(h1, 3600)
    e = me.IndexDip()
    e.prepare(x)
    close_bars = [k for k in range(x.n) if x.dc_of[k] >= 0]
    own = {x.t[k] + 3600: x.c[k] for k in close_bars}
    research = k2.broker_daily(symbol)
    theirs = dict(zip(daily_utc(research.index), research["close"], strict=True))
    assert set(theirs) - set(own) == {int(pd.Timestamp("2021-12-31 21:00", tz="UTC").value // 10**9)}
    assert set(own) <= set(theirs) and all(own[u] == pytest.approx(theirs[u], abs=1e-9) for u in own)
    # the rule of B53, by its own code, on E8's closes and the lowest bid since the close before
    lows = [min(x.l[b] for b in range((close_bars[j - 1] + 1) if j else 0, k + 1)) for j, k in enumerate(close_bars)]
    index = pd.to_datetime([x.t[k] + 3600 for k in close_bars], unit="s")
    t = k2.dip_trades(pd.Series([x.c[k] for k in close_bars], index=index), low=pd.Series(lows, index=index),
                      stop_mult=k2.STOP_MULT, cost=0.0)  # fmt: skip
    assert [index[x.dc_of[k]] for k in close_bars if x.dc_opens[k]] == t["day"].tolist()
    assert [index[x.dc_of[k]] for k in close_bars if x.dc_why[k] == me.DIP_EXITS] == t["out"].tolist()
    # on the research's own closes: the trades of B53 (43 and 45), the same days but for the 2021-12-31 effect
    judged = k2.dip_trades(research["close"], low=research["low"], stop_mult=k2.STOP_MULT, cost=0.0)
    judged_days = set(daily_utc(pd.DatetimeIndex(judged["day"])))
    mirror_days = {x.t[k] + 3600 for k in close_bars if x.dc_opens[k]}
    assert len(judged) == {"USTECm": 43, "US500m": 45}[symbol]
    assert len(judged_days ^ mirror_days) <= 2, sorted(judged_days ^ mirror_days)


# ----------------------------------------------------------------------------- E7 against its research code


@NEEDS_STORE
def test_e7_takes_the_research_trades_on_the_brokers_bars():
    """From 2023 on (the mirror is slow in Python): every entry of B53's K1B on USTEC, at its look, with its side;
    and its exits at the band are the mirror's rule exits. A look bar that is missing is a look the EA cannot act
    on: such entries are counted, not compared."""
    bars, spec = store.load("USTECm")
    g = k1.session_grid(bars, k1.NEW_YORK)
    research = k1.noise_area(g, float(spec["point"]))
    part = bars[bars.index >= "2023-01-01"]
    x = ctx_of(frame_of(part), 60, float(spec["point"]))
    e = me.NoiseArea()
    e.prepare(x)
    first_day = pd.Timestamp("2023-02-15")  # after the mirror's own 14 full sessions and some
    at = {(int(x.ns_close_utc[x.ns_of[k]]), x.ns_min[k]): k for k in range(x.n) if x.ns_of[k] >= 0}
    want, missing = set(), 0
    for t in research[research["day"] >= first_day].itertuples():
        close_utc = int(g.open_utc[g.days.get_loc(t.day)]) + 390 * 60
        key = (close_utc, int(t.minute_in) - 1)
        if key in at:
            want.add((key, int(t.side)))
        else:
            missing += 1
    got = {
        ((int(x.ns_close_utc[x.ns_of[k]]), x.ns_min[k]), x.na_side[k])
        for k in range(x.n)
        if x.na_why[k] == me.NA_OPENS and x.t[k] >= int(first_day.value // 10**9)
    }
    assert got == want and len(want) > 700 and missing <= 3
    checked = 0
    for t in research[(research["day"] >= first_day) & (research["exit_kind"] == "band")].itertuples():
        close_utc = int(g.open_utc[g.days.get_loc(t.day)]) + 390 * 60
        k = at.get((close_utc, int(t.minute_out) - 1))
        if k is not None:
            assert e.exit_now(x, k, int(t.side)), t
            checked += 1
    assert checked > 300


def test_e7_skips_the_short_sessions_and_needs_14_full_ones():
    e = me.NoiseArea()
    rows = []
    for day in range(25):
        d = ck.date(2026, 11, 2) + day * ck.DAY_S
        if ck.day_of_week(d) in (0, 6):
            continue
        open_utc = ck.local_to_utc(d + 570 * 60, ck.TZ_NEWYORK)
        for m in range(390):
            p = 100.0 + 0.001 * m
            rows.append((open_utc + m * 60, p, p + 0.01, p - 0.01, p, 10, 5))
    x = ctx_of(pd.DataFrame(rows, columns=["time_utc", "open", "high", "low", "close", "spread", "tick_volume"]), 60)
    e.prepare(x)
    whys = {}
    for k in range(x.n):
        if e.wants(x.t[k]):
            whys.setdefault(int(x.ns_close_utc[x.ns_of[k]]), set()).add(x.na_why[k])
    days = sorted(whys)
    assert whys[days[0]] == {me.NA_HISTORY} and whys[days[13]] == {me.NA_HISTORY}
    thanksgiving = int(ck.local_to_utc(ck.date(2026, 11, 26) + 960 * 60, ck.TZ_NEWYORK))
    assert whys[thanksgiving] == {me.NA_SHORT_DAY}
    assert whys[days[14]] <= {me.NA_INSIDE, me.NA_OPENS, me.NA_HOLDING}  # the 15th session is traded


# ----------------------------------------------------------------------------- what ships


def test_e7_and_e8_ship_off_with_their_symbols():
    d = default_inputs()
    assert d["E7_Enable"] == "false" and d["E7_Symbols"] == "USTEC" and d["E7_Magic"] == "270107"
    assert d["E8_Enable"] == "false" and d["E8_Symbols"] == "USTEC,US500" and d["E8_Magic"] == "270108"


@pytest.mark.parametrize("name", ["noise_area-USTEC", "index_dip-USTEC", "index_dip-US500"])
def test_the_parity_fixtures_are_the_mirrors_decisions(name):
    """The MQL5 parity suite reads these; they must be what the mirror decides on the committed bars."""
    from tools import fixtures

    engine_name, base = name.split("-")
    tf = "M1" if engine_name == "noise_area" else "H1"
    with gzip.open(FIXTURE / f"{base}-{tf}-bars.csv.gz", "rt") as f:
        bars = pd.read_csv(f)
    with gzip.open(FIXTURE / f"{name}-expected.csv.gz", "rt") as f:
        expected = pd.read_csv(f, keep_default_na=False)
    with gzip.open(FIXTURE / f"{name}-exits.csv.gz", "rt") as f:
        expected_exits = pd.read_csv(f)
    got, exits = fixtures.index_decisions(engine_name, base, bars)
    assert len(got) == len(expected) > 1000
    assert got["signal"].tolist() == expected["signal"].tolist() and got["signal"].sum() > 40
    assert got["reason"].tolist() == expected["reason"].tolist()
    assert exits.equals(expected_exits)
