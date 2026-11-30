"""The grade over the engines' own signals (tools/research/grade.py, PRD 16 B44): what a rule may read, how it is
chosen, and that neither looks ahead."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tools.research import grade


def trades(n: int = 1200, seed: int = 5, edge: float = 0.0) -> pd.DataFrame:
    """`n` trades over three years with random features. With `edge`, the trades the H4 trend agrees with make
    that much more R on average."""
    rng = np.random.default_rng(seed)
    when = pd.Timestamp("2023-01-03", tz="UTC") + pd.to_timedelta(np.sort(rng.uniform(0, 1030, n)), unit="D")
    side = rng.choice([1, -1], n)
    h4 = rng.choice([1.0, -1.0], n)
    r = rng.normal(0.0, 1.2, n) + np.where(h4 == side, edge, 0.0)
    return pd.DataFrame(
        {
            "open_time_utc": when,
            "close_time_utc": when + pd.Timedelta(hours=2),
            "slot": rng.choice(["E1L", "E2"], n),
            "base": rng.choice(["XAUUSD", "EURUSD"], n),
            "dir": side,
            "r": r,
            "net": r * 50.0,
            "open_price": 100.0,
            "initial_sl": 99.0,
            "spread_at_entry_pts": 10.0,
            "point": 0.01,
            "h1": rng.choice([1.0, -1.0, 0.0], n),
            "h4": h4,
            "rank": rng.uniform(0, 100, n),
            "stop_atr": rng.uniform(0.5, 3.0, n),
            "spread_share": rng.uniform(0.01, 0.3, n),
            "prev_day": rng.choice([1.0, -1.0], n),
            "confluence": rng.random(n) < 0.2,
            "weekday": rng.integers(0, 5, n),
        }
    )


def windows() -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    starts = pd.date_range("2024-01-02", periods=7, freq=pd.DateOffset(months=3), tz="UTC")
    return [(a, a + pd.DateOffset(months=3)) for a in starts]


def test_the_rules_are_one_condition_or_two_that_read_different_things():
    rules = grade.rules()
    assert len(grade.CONDITIONS) == 15
    assert len(rules) == 15 + 91 == len(set(rules))
    for rule in rules:
        assert 1 <= len(rule) <= 2 and all(name in grade.CONDITIONS for name in rule)
        for group in grade.GROUPS:
            assert sum(name in group for name in rule) <= 1, rule
    assert ("h4", "tue") in rules and ("rank50", "rank70") not in rules and ("mon", "tue") not in rules


def test_a_value_that_is_not_known_is_a_no():
    t = trades(20)
    for col in ("h1", "h4", "rank", "stop_atr", "spread_share", "prev_day"):
        t[col] = np.nan
    t["confluence"] = False
    t["weekday"] = 6
    m = grade.masks(t, {"tight": 1.0, "wide": 2.0, "cheap": 0.1})
    assert list(m.columns) == list(grade.CONDITIONS)
    assert not m.to_numpy().any()
    t["h1"] = 0.0  # a trend still warming up agrees with nobody
    assert not grade.masks(t, {"tight": 1.0, "wide": 2.0, "cheap": 0.1})["h1"].any()


def test_a_planted_edge_is_found_and_graded_out_of_sample():
    t = trades(edge=0.6)
    walked, picks = grade.walk(t, windows())
    assert all(p["rule"] and "h4" in p["rule"] for p in picks), picks
    s = grade.summary(walked)
    assert s["graded"]["avg_r"] > s["rest"]["avg_r"] + 0.3 and s["difference_t"] > 3
    assert s["graded"]["trades"] + s["rest"]["trades"] == s["all"]["trades"] == len(walked)


def test_noise_gives_no_grade_worth_having():
    """With nothing to find, the rule that looked best in each training window makes nothing out of sample."""
    ts = []
    for seed in range(8):
        walked, _ = grade.walk(trades(seed=seed), windows())
        s = grade.summary(walked)
        ts.append(s["difference_t"])
        assert abs(s["graded"]["t"]) < 3.0, (seed, s["graded"])
    assert abs(float(np.mean(ts))) < 1.0, ts


def test_a_rule_is_chosen_from_the_twelve_months_before_its_window_only():
    t = trades(edge=0.3)
    wins = windows()
    _, before = grade.walk(t, wins)
    a, b = wins[3]
    changed = t.copy()
    later = changed["open_time_utc"] >= a
    changed.loc[later, "r"] = -changed.loc[later, "r"] * 3.0  # whatever happens from the window on ...
    changed.loc[later, "stop_atr"] = 9.0
    _, after = grade.walk(changed, wins)
    assert after[3] == before[3] and after[:3] == before[:3]  # ... its rule, and the earlier ones, are the same
    # and trades older than the twelve months are not read either
    old = t.copy()
    early = old["open_time_utc"] < a - pd.DateOffset(months=grade.TRAIN_MONTHS)
    old.loc[early, "r"] = 5.0
    assert grade.walk(old, wins)[1][3] == before[3]


def test_the_thresholds_come_from_the_training_window():
    t = trades()
    a, b = windows()[2]
    when = t["open_time_utc"]
    train = t[(when >= a - pd.DateOffset(months=12)) & (when < a)]
    th = grade.thresholds(train)
    assert th["tight"] == pytest.approx(train["stop_atr"].quantile(1 / 3))
    assert th["wide"] == pytest.approx(train["stop_atr"].quantile(2 / 3))
    assert th["cheap"] == pytest.approx(train["spread_share"].median())
    test = t[(when >= a) & (when < b)].copy()
    test["stop_atr"] *= 100.0  # the window's own stops do not move the threshold they are held against
    assert not grade.masks(test, th)["tight"].any() and grade.masks(test, th)["wide"].all()


def test_no_rule_when_too_few_trades_were_seen():
    t = trades(60)
    rule, _ = grade.choose(t.iloc[: grade.MIN_TRAIN_TRADES - 1])
    assert rule is None
    walked, picks = grade.walk(t.iloc[:30], windows())
    assert not walked["graded"].any() and all(p["rule"] is None for p in picks)


def test_confluence_reads_only_earlier_trades_of_another_engine_on_the_same_side():
    t0 = pd.Timestamp("2024-05-06 08:00", tz="UTC")
    rows = [
        ("E2", "XAUUSD", 1, 0),  # the first: nothing before it
        ("E3", "XAUUSD", 1, 60),  # E2 entered the same side an hour before
        ("E3", "XAUUSD", -1, 90),  # the other side: no
        ("E2", "EURUSD", 1, 100),  # another symbol: no
        ("E2", "XAUUSD", 1, 120),  # E3 two hours... one hour before, same side
        ("E2", "XAUUSD", 1, 121),  # only its own engine in between counts for nothing; E3 at 60 still does
        ("E1L", "XAUUSD", 1, 60 + 4 * 60 + 122),  # more than four hours after every other engine's entry
    ]
    t = pd.DataFrame(
        {
            "slot": [r[0] for r in rows],
            "base": [r[1] for r in rows],
            "dir": [r[2] for r in rows],
            "open_time_utc": [t0 + pd.Timedelta(minutes=r[3]) for r in rows],
        }
    )
    assert grade.confluence(t).tolist() == [False, True, False, False, True, True, False]


def test_the_bar_features_never_read_a_later_bar():
    rng = np.random.default_rng(11)
    n = 3000
    idx = pd.date_range("2024-03-03 22:00", periods=n, freq="15min", tz="UTC")
    c = 1.1 + np.cumsum(rng.normal(0, 0.0005, n))
    o = np.concatenate([[c[0]], c[:-1]])
    bars = pd.DataFrame(
        {"open": o, "high": np.maximum(o, c) + 0.0002, "low": np.minimum(o, c) - 0.0002, "close": c}, index=idx
    )
    full = grade.bar_features(bars, 900)
    assert set(full["h1"].unique()) <= {-1.0, 0.0, 1.0} and full["rank"].dropna().between(0, 100).all()
    for cut in (700, 1501, 2222):
        part = grade.bar_features(bars.iloc[:cut], 900)
        for col in full.columns:
            np.testing.assert_allclose(full[col].to_numpy()[:cut], part[col].to_numpy(), equal_nan=True, err_msg=col)
    # the previous day's direction is the day before's, never today's
    day = bars.index.normalize()
    daily = bars.groupby(day).agg(open=("open", "first"), close=("close", "last"), n=("close", "size"))
    whole = daily[daily["n"] == 96]
    d = whole.index[3]
    assert whole.index[2] == d - pd.Timedelta(days=1)
    want = np.sign(whole["close"].iloc[2] - whole["open"].iloc[2])
    assert (full["prev_day"].to_numpy()[day == d] == want).all()


def test_the_graded_trades_must_pass_the_gate_and_beat_the_rest():
    good = {"trades": 200, "pf": 1.5, "avg_r": 0.2, "sum_r": 40.0, "t": 2.5, "stressed_r": 30.0, "dd": 6.0, "win": 0.5}
    rest = {**good, "avg_r": 0.1}
    assert grade.fails(good, rest) == []
    assert any("no better than the rest" in f for f in grade.fails(good, {**rest, "avg_r": 0.25}))
    assert any("trades" in f for f in grade.fails({**good, "trades": 99}, rest))
    assert any("profit factor" in f for f in grade.fails({**good, "pf": 1.29}, rest))
    assert any(f.startswith("t ") for f in grade.fails({**good, "t": 1.6}, rest))
    assert any("1.5x spread" in f for f in grade.fails({**good, "stressed_r": 0.0}, rest))
    assert any("drawdown" in f for f in grade.fails({**good, "dd": 15.1}, rest))


def test_the_signal_bar_is_read_from_the_signal_id(tmp_path, monkeypatch):
    head = (
        "kind,ticket,signal_id,engine,symbol,base,side,open_time_utc,close_time_utc,open_price,requested_price,"
        "close_price,initial_sl,sl,tp,volume,profit,commission,swap,net,r,mfe_r,mae_r,exit,spread_at_entry_pts,"
        "slippage_pts,equity_at_entry,risk_pct\n"
    )
    row = (
        "live,3,E3-63B3E080-2,supply_demand,XAUUSDm,XAUUSD,buy,2023.01.03 08:15:00,2023.01.03 08:23:40,1844.017,"
        "1844.017,1839.429,1839.429,1839.429,1850.899,0.1,-45.88,0.00,0.00,-45.88,-1.000,0.059,0.842,sl,200,0,"
        "9999.36,0.5\n"
    )
    folder = tmp_path / "select" / "e3-xauusd-now"
    folder.mkdir(parents=True)
    (folder / "trades.csv").write_text(head + row)
    monkeypatch.setattr(grade, "JOURNALS", tmp_path)
    monkeypatch.setattr(grade, "pairs", lambda: [("E3", "XAUUSD")])
    t = grade.load_trades("choose")
    assert len(t) == 1 and t["slot"][0] == "E3" and t["tf_s"][0] == 900 and t["dir"][0] == 1
    # the bar opened at 08:00 UTC and closed at 08:15, when the trade was opened
    assert pd.Timestamp(t["bar_utc"][0], unit="s", tz="UTC") == pd.Timestamp("2023-01-03 08:00", tz="UTC")
    monkeypatch.setattr(grade, "pairs", lambda: [("E2", "XAUUSD")])
    with pytest.raises(FileNotFoundError):
        grade.load_trades("choose")
