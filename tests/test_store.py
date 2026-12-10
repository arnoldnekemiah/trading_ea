"""The lab's exported bars and the public closes as the eleventh search keeps them (tools/research/store.py,
tools/research/public.py; PRD 16 B53). No MetaTrader and no network needed."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from tools.research import public, store

SPEC = """key,value
symbol,US500m
description,US SPX 500 Index
currency_profit,USD
digits,1
point,0.1000000000
tick_size,0.1000000000
tick_value,0.1000000000
contract_size,1.00000000
volume_min,0.14000000
volume_step,0.01000000
volume_max,1000.00000000
swap_mode,1
swap_long,-0.00000000
swap_short,0.00000000
account_leverage,2000000000
server,Exness-MT5Trial9
first_server_M1,1609718400
first_terminal_M1,1609718400
bars_M1,3
first_utc_M1,1609770600
last_utc_M1,1609770720
utc_offset_from,input
utc_offset_first_s_M1,0
utc_offset_s_M1,0
"""
BARS = """time_utc,open,high,low,close,spread,tick_volume
1609770600,3700.5,3701.0,3700.1,3700.8,4,31
1609770660,3700.8,3702.2,3700.7,3702.0,4,45
1609770720,3702.0,3702.4,3701.5,3701.9,5,28
"""


def dump(tmp_path, spec: str = SPEC, bars: str = BARS):
    folder = tmp_path / "dump"
    folder.mkdir(exist_ok=True)
    (folder / "US500m-spec.csv").write_text(spec)
    (folder / "US500m-M1-bars.csv").write_text(bars)
    return folder


def test_an_export_is_kept_as_bars_and_what_the_terminal_says_of_the_symbol(tmp_path):
    done = store.convert("US500m", "M1", dump(tmp_path), tmp_path / "data")
    assert done["bars"] == 3 and done["first"].startswith("2021-01-04 14:30")
    bars, spec = store.load("US500m", "M1", tmp_path / "data")
    assert list(bars.columns) == store.COLUMNS and str(bars.index.tz) == "UTC"
    assert bars["close"].tolist() == [3700.8, 3702.0, 3701.9] and bars["spread"].tolist() == [4, 4, 5]
    assert (spec["volume_min"], spec["contract_size"], spec["point"]) == (0.14, 1, 0.1)
    assert spec["symbol"] == "US500m" and spec["account_leverage"] == 2_000_000_000 and spec["bars_M1"] == 3
    assert store.have("US500m", "M1", tmp_path / "data") and not store.have("USTECm", "M1", tmp_path / "data")
    assert json.loads((tmp_path / "data" / "US500m" / "spec.json").read_text())["server"] == "Exness-MT5Trial9"


def test_a_download_that_was_not_finished_is_refused(tmp_path):
    """The server's history starts on 2020-06-01, the file on 2021-01-04: the terminal had only its newest part."""
    late = SPEC.replace("first_server_M1,1609718400", "first_server_M1,1590969600")
    with pytest.raises(ValueError, match="218 days after the server's history does"):
        store.convert("US500m", "M1", dump(tmp_path, late), tmp_path / "data")
    assert not store.have("US500m", "M1", tmp_path / "data")  # nothing is kept of it
    week = SPEC.replace("first_server_M1,1609718400", "first_server_M1,1609459200")  # 3.6 days earlier: a weekend
    assert store.convert("US500m", "M1", dump(tmp_path, week), tmp_path / "data")["bars"] == 3


def test_times_written_with_another_offset_than_the_servers_are_refused(tmp_path):
    """2026-12-09: the lab terminal read the Exness server as UTC+1 while it started, and every bar of the export
    was an hour early. The script now records the offset it applied, and the store compares it with the server's."""
    early = SPEC.replace("utc_offset_from,input", "utc_offset_from,terminal").replace("_s_M1,0", "_s_M1,3600")
    with pytest.raises(ValueError, match=r"UTC offset of \+1.0 h \(read from the terminal\).*is on UTC\+0.0 h"):
        store.convert("US500m", "M1", dump(tmp_path, early), tmp_path / "data")
    assert not store.have("US500m", "M1", tmp_path / "data")
    season = SPEC.replace("utc_offset_first_s_M1,0", "utc_offset_first_s_M1,7200")  # the oldest bar alone is off
    assert (
        "UTC offset of +2.0 h"
        in store.clock_problems(store.read_spec(dump(tmp_path, season) / "US500m-spec.csv"), "M1")[0]
    )
    silent = "\n".join(line for line in SPEC.splitlines() if not line.startswith("utc_offset")) + "\n"
    with pytest.raises(ValueError, match="does not say which UTC offset"):  # an export of before the check
        store.convert("US500m", "M1", dump(tmp_path, silent), tmp_path / "data")
    other = SPEC.replace("server,Exness-MT5Trial9", "server,SomeBroker-Live")
    with pytest.raises(ValueError, match="'SomeBroker-Live' is not known"):  # no offset is guessed
        store.convert("US500m", "M1", dump(tmp_path, other), tmp_path / "data")
    assert store.server_offset("Exness-MT5Real31") == 0 and store.server_offset("SomeBroker-Live") is None
    assert store.convert("US500m", "M1", dump(tmp_path), tmp_path / "data")["bars"] == 3


def test_the_labs_export_sets_give_the_servers_offset(tmp_path):
    """The offset is an input of the export, 0 on the Exness lab, and is never left to the terminal's reading (99)."""
    paths = store.write_sets(tmp_path)
    assert [p.name for p in paths] == [
        "export-us500.set",
        "export-ustec.set",
        "export-de30.set",
        "export-xauusd-h1.set",
    ]
    text = paths[0].read_bytes().decode("utf-16")
    assert "InpSymbol=US500m\r\n" in text and "InpTimeframes=M1\r\n" in text and "InpFrom=\r\n" in text
    assert "InpServerUtcOffsetHours=0\r\n" in text and "InpServerDst=0\r\n" in text and "InpWaitSeconds=1500" in text
    assert "InpTimeframes=H1" in paths[3].read_bytes().decode("utf-16")
    with pytest.raises(ValueError, match="not known"):
        store.export_inputs("US500", "M1", server="SomeBroker-Live")


def test_bars_that_cannot_be_are_refused(tmp_path):
    spec = store.read_spec(dump(tmp_path) / "US500m-spec.csv")
    good = store.read_bars(tmp_path / "dump" / "US500m-M1-bars.csv")
    assert store.problems(good, spec, "M1") == []
    assert store.problems(good.iloc[:0], spec, "M1") == ["no bars"]
    assert store.problems(good.iloc[::-1], spec, "M1") == ["the bar times do not rise"]
    upside_down = good.assign(high=good["low"] - 1.0)
    assert store.problems(upside_down, spec, "M1") == ["a bar has a price that cannot be"]
    with pytest.raises(FileNotFoundError):
        store.convert("USTECm", "M1", tmp_path / "dump", tmp_path / "data")


def test_the_public_closes_are_read_as_they_are_served():
    closes = public.parse_fred("observation_date,NASDAQ100\n2026-12-03,26010.5\n2026-12-04,.\n2026-12-07,26120.25\n")
    assert closes.tolist() == [26010.5, 26120.25]  # a day without a value (a holiday) is left out
    assert list(closes.index) == [pd.Timestamp("2026-12-03"), pd.Timestamp("2026-12-07")]
    rows = [[1502928000000, "4261.48", "4485.39", "4200.74", "4285.08", "795.15", 1503014399999, "x", 1, "y", "z", "0"]]
    bars = public.parse_klines(rows)
    assert bars.index[0] == pd.Timestamp("2017-08-17") and bars["close"].iloc[0] == 4285.08
    assert list(bars.columns) == ["open", "high", "low", "close"]


def test_a_kept_copy_is_read_before_the_network_is_asked(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(public, "get", lambda url: calls.append(url) or "observation_date,SP500\n2026-12-07,7222.54\n")
    assert public.fred("SP500", out=tmp_path).tolist() == [7222.54]
    assert public.fred("SP500", out=tmp_path).tolist() == [7222.54] and len(calls) == 1  # the second time from the file
    assert "id=SP500" in calls[0] and "fred.stlouisfed.org" in calls[0]
    public.fred("SP500", refresh=True, out=tmp_path)
    assert len(calls) == 2
