"""The lab terminal's exported bars, kept for the eleventh search (PRD section 16 B53)

    python -m tools.research.store --sets                           # the lab's export sets (build/ is not kept)
    LAB_TIMEOUT=3600 scripts/lab_terminal.sh script ExportBars export-us500.set   # one symbol a call
    python -m tools.research.store US500m USTECm DE30m XAUUSDm:H1   # -> out/research/data/<symbol>/

`ExportBars` writes `<symbol>-<TF>-bars.csv` (time_utc, open, high, low, close, spread in points, tick volume; bid
prices, UTC open times) and `<symbol>-spec.csv`: what the terminal says of the symbol (contract size, smallest lot,
swaps) and how far back the server's own history goes. This turns them into `<TF>.parquet` and `spec.json` under
`out/research/data/<symbol>/`, which is not committed. Nothing is written into the old bot's data folder.

A file is refused when it is not what it says: no bars, times that do not rise, bars that start later than the
server's history does (the terminal had not finished downloading: run the export again), or times written with
another UTC offset than the server's own. On 2026-12-09 an export that read the offset from the terminal as it
started wrote every time an hour early: the lab's sets now give the offset (`ServerUtcOffsetHours=0`), the script
records what it applied, and this module compares it with `SERVER_OFFSET_S`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from tools.presets import ROOT
from tools.tester import plan

DUMP = ROOT / "build" / "lab" / "MQL5" / "Files" / "Neke" / "dump"
DATA = ROOT / "out" / "research" / "data"
COLUMNS = ["open", "high", "low", "close", "spread", "tick_volume"]
LATE_DAYS = 7  # the first bar may be this many days after the server's first date (a weekend, a holiday)
# Server time minus UTC, in seconds, by the start of the server's name; a server with daylight saving does not
# belong here. Exness: UTC all year (the EA's own "server time is UTC+0.0" on the owner's terminal, and the index
# CFDs' daily break, which sits at 17:00 to 18:00 New York in the exported bars only with an offset of 0).
SERVER_OFFSET_S = {"Exness": 0}
LAB_PRESETS = ROOT / "build" / "lab" / "MQL5" / "Presets"
LAB_SERVER = "Exness"  # the lab terminal runs on an Exness demo account only (CLAUDE.md)
EXPORTS = {  # the eleventh search's exports: set name -> (symbol, timeframe)
    "export-us500": ("US500m", "M1"), "export-ustec": ("USTECm", "M1"), "export-de30": ("DE30m", "M1"),
    "export-xauusd-h1": ("XAUUSDm", "H1"),
}  # fmt: skip
NUMBERS = (
    "digits", "point", "tick_size", "tick_value", "contract_size", "volume_min", "volume_step", "volume_max",
    "stops_level", "spread_now", "swap_mode", "swap_long", "swap_short", "swap_rollover3days", "margin_initial",
    "trade_mode", "account_leverage",
)  # fmt: skip


def read_spec(path: Path) -> dict:
    """`key,value` lines -> a dict; the numbers as numbers, and the per-timeframe facts (first_server_M1, bars_M1,
    ...) as integers."""
    spec: dict = {}
    for line in path.read_text().splitlines()[1:]:
        key, _, value = line.partition(",")
        if not key:
            continue
        if key in NUMBERS or key.split("_")[0] in ("first", "last", "bars") or key.startswith("utc_offset_s_"):
            number = float(value)
            spec[key] = int(number) if number == int(number) and key not in ("point", "tick_size") else number
        else:
            spec[key] = value
    return spec


def read_bars(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.index = pd.to_datetime(df.pop("time_utc"), unit="s", utc=True)
    df.index.name = "time"
    return df[COLUMNS]


def seconds(index: pd.DatetimeIndex) -> np.ndarray:
    """Unix seconds of a time index, whatever resolution pandas keeps it in (seconds, micro- or nanoseconds)."""
    return index.as_unit("s").asi8.astype(np.int64)


def server_offset(server: str) -> int | None:
    """The known UTC offset of a broker's server, in seconds; None when this module does not know the server."""
    for start, offset in SERVER_OFFSET_S.items():
        if server.startswith(start):
            return offset
    return None


def clock_problems(spec: dict, tf: str) -> list[str]:
    """Were the times written with the server's own UTC offset?"""
    server = str(spec.get("server", ""))
    known = server_offset(server)
    applied = [spec.get(f"utc_offset_first_s_{tf}"), spec.get(f"utc_offset_s_{tf}")]
    if None in applied:
        return ["the export does not say which UTC offset it wrote the times with: run ExportBars again"]
    if known is None:
        return [f"the UTC offset of the server {server!r} is not known: name it in store.SERVER_OFFSET_S"]
    wrong = sorted({int(a) for a in applied if int(a) != known})
    if wrong:
        return [
            f"the times were written with a UTC offset of {wrong[0] / 3600.0:+.1f} h (read from the "
            f"{spec.get('utc_offset_from', '?')}), and the server {server} is on UTC{known / 3600.0:+.1f} h: run "
            f"ExportBars with ServerUtcOffsetHours={known / 3600.0:g}"
        ]
    return []


def problems(bars: pd.DataFrame, spec: dict, tf: str) -> list[str]:
    """Why these bars are not to be used; empty when they are."""
    if bars.empty:
        return ["no bars"]
    out = clock_problems(spec, tf)
    if not bars.index.is_monotonic_increasing or bars.index.has_duplicates:
        out.append("the bar times do not rise")
    if (bars[["open", "high", "low", "close"]] <= 0).any().any() or (bars["high"] < bars["low"]).any():
        out.append("a bar has a price that cannot be")
    first_server = int(spec.get(f"first_server_{tf}", 0))
    if first_server > 0:
        late = (bars.index[0].timestamp() - first_server) / 86400.0
        if late > LATE_DAYS:
            out.append(
                f"the bars start {bars.index[0]:%Y-%m-%d}, {late:.0f} days after the server's history does "
                f"({pd.Timestamp(first_server, unit='s'):%Y-%m-%d}): the download was not finished"
            )
    return out


def export_inputs(symbol: str, tf: str, server: str = LAB_SERVER) -> dict:
    """`ExportBars`' inputs for every bar the server has of one symbol. The server's UTC offset is given, not read
    from the terminal: a script that starts with the terminal can read it wrong."""
    offset = server_offset(server)
    if offset is None:
        raise ValueError(f"the UTC offset of the server {server!r} is not known: name it in store.SERVER_OFFSET_S")
    return {
        "InpSymbol": symbol, "InpTimeframes": tf, "InpFrom": "", "InpTo": "",
        "InpServerUtcOffsetHours": f"{offset / 3600.0:g}", "InpServerDst": 0, "InpWaitSeconds": 1500,
    }  # fmt: skip


def write_sets(folder: Path | None = None) -> list[Path]:
    """The lab's export sets, one a symbol, into the lab's Presets folder."""
    folder = folder or LAB_PRESETS
    paths = []
    for name, (symbol, tf) in EXPORTS.items():
        plan.write_set_file(folder / f"{name}.set", export_inputs(symbol, tf))
        paths.append(folder / f"{name}.set")
    return paths


def convert(symbol: str, tf: str = "M1", dump: Path | None = None, data: Path | None = None) -> dict:
    """One exported symbol and timeframe into the store; returns what was written, or raises with the reason."""
    dump, data = dump or DUMP, data or DATA
    spec = read_spec(dump / f"{symbol}-spec.csv")
    bars = read_bars(dump / f"{symbol}-{tf}-bars.csv")
    bad = problems(bars, spec, tf)
    if bad:
        raise ValueError(f"{symbol} {tf}: " + "; ".join(bad))
    out = data / symbol
    out.mkdir(parents=True, exist_ok=True)
    bars.to_parquet(out / f"{tf}.parquet")
    (out / "spec.json").write_text(json.dumps(spec, indent=1))
    return {"symbol": symbol, "tf": tf, "bars": len(bars), "first": str(bars.index[0]), "last": str(bars.index[-1])}


def load(symbol: str, tf: str = "M1", data: Path | None = None) -> tuple[pd.DataFrame, dict]:
    folder = (data or DATA) / symbol
    return pd.read_parquet(folder / f"{tf}.parquet"), json.loads((folder / "spec.json").read_text())


def have(symbol: str, tf: str = "M1", data: Path | None = None) -> bool:
    folder = (data or DATA) / symbol
    return (folder / f"{tf}.parquet").exists() and (folder / "spec.json").exists()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("symbols", nargs="*", help="the broker's names; SYMBOL:TF for another timeframe than M1")
    parser.add_argument("--sets", action="store_true", help="write the lab's export sets and stop")
    args = parser.parse_args(argv)
    if args.sets:
        for path in write_sets():
            print(path)
        return 0
    failed = 0
    for item in args.symbols:
        symbol, _, tf = item.partition(":")
        try:
            print(convert(symbol, tf or "M1"))
        except (ValueError, FileNotFoundError) as e:
            print(f"REFUSED {e}")
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
