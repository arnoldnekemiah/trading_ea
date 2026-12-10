"""Long daily closes from public sources, for the daily rules of the eleventh search (PRD section 16 B53)

    python -m tools.research.public            # fetch what is missing: out/research/public/
    python -m tools.research.public --refresh  # fetch everything again

The broker's own history is a few years long. A daily rule that trades eight times a year needs decades, so its
long test is on public prices:

  FRED (the St. Louis Fed's download, closes only): NASDAQ100 from 1986, NASDAQCOM from 1971, SP500 (ten years)
  Binance (public market data): BTCUSDT daily bars from 2017

Research only: the EA makes no network call but the licence check. Nothing about the owner or the account is
sent; the requests name a public series and nothing else. The files are kept under out/research/public/, which is
not committed, so that a study can be repeated on the prices it was first run on.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

from tools.presets import ROOT

OUT = ROOT / "out" / "research" / "public"
FRED = {"NASDAQ100": "Nasdaq 100", "NASDAQCOM": "Nasdaq Composite", "SP500": "S&P 500"}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
BINANCE_URL = "https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1d&limit=1000&startTime={start}"
BINANCE_FIRST_MS = 1_483_228_800_000  # 2017-01-01
DAY_MS = 86_400_000


def parse_fred(text: str) -> pd.Series:
    """FRED's CSV (a date column and one value column, "." for a day without a value) -> closes by day."""
    df = pd.read_csv(io.StringIO(text))
    closes = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    closes.index = pd.to_datetime(df.iloc[:, 0])
    closes.index.name = "date"
    return closes.dropna().rename("close").astype(float)


def parse_klines(rows: list[list]) -> pd.DataFrame:
    """Binance's daily bars (open time in ms, open, high, low, close, ...) -> a frame by UTC day."""
    df = pd.DataFrame([r[:5] for r in rows], columns=["time", "open", "high", "low", "close"])
    df.index = pd.to_datetime(df.pop("time").astype("int64"), unit="ms")
    df.index.name = "date"
    return df.astype(float)


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310  (a fixed https address of a public source)
        return r.read().decode()


def fetch_fred(series: str) -> pd.Series:
    return parse_fred(get(FRED_URL.format(series=series)))


def fetch_binance(symbol: str = "BTCUSDT") -> pd.DataFrame:
    rows: list[list] = []
    start = BINANCE_FIRST_MS
    while True:
        part = json.loads(get(BINANCE_URL.format(symbol=symbol, start=start)))
        if not part:
            break
        rows += part
        start = int(part[-1][0]) + DAY_MS
        if len(part) < 1000:
            break
    bars = parse_klines(rows)
    return bars.iloc[:-1]  # the last bar is the day still open


def fred(series: str, refresh: bool = False, out: Path | None = None) -> pd.Series:
    """The series' daily closes, from the kept copy when there is one."""
    file = (out or OUT) / f"fred-{series}.csv"
    if refresh or not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        fetch_fred(series).to_csv(file)
    return pd.read_csv(file, index_col=0, parse_dates=True)["close"]


def binance(symbol: str = "BTCUSDT", refresh: bool = False, out: Path | None = None) -> pd.DataFrame:
    file = (out or OUT) / f"binance-{symbol}-1d.csv"
    if refresh or not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        fetch_binance(symbol).to_csv(file)
    return pd.read_csv(file, index_col=0, parse_dates=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", action="store_true", help="fetch again what is already kept")
    args = parser.parse_args(argv)
    for series, name in FRED.items():
        closes = fred(series, args.refresh)
        print(f"{name:18s} {len(closes):6d} closes  {closes.index[0]:%Y-%m-%d} to {closes.index[-1]:%Y-%m-%d}")
    bars = binance("BTCUSDT", args.refresh)
    print(f"{'BTCUSDT':18s} {len(bars):6d} days    {bars.index[0]:%Y-%m-%d} to {bars.index[-1]:%Y-%m-%d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
