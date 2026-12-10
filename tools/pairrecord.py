"""Each engine-symbol pair's tested record, for the panel and the Report (PRD 16 B54 (3), (4)).

    python -m tools.pairrecord table   # from the local test results: tests/fixtures/pair_record.json (+ R values)
    python -m tools.pairrecord mql5    # from the committed table: mql5/Include/Neke/PairRecord.mqh

Where a record comes from (nothing is run here; every source is a test already made and written up):
  - E1L, E1U, E2, E3, E5 at their current hours: the Strategy Tester journals of `python -m tools.tester.hours`
    (out/hours/select/<slot>-<base>-now and out/hours/holdout/...; docs/hours-check.md), both periods;
  - E6 at its shipped setting (Hours Always): the research lab's trades (out/research/choose and holdout,
    scalp_always-<symbol>.parquet; docs/scalper.md), both periods;
  - E7 and E8 (PRD 16 B55): the eleventh search's own code on the broker's bars (B53): the noise area on USTEC at
    the recorded spread, and the dip rule with the stop the EA carries and the broker's overnight charge.

Each trade is one R: its result over what it risked. The table keeps the count, profit factor (of R), total R, the
average R and its standard deviation, and the verdict in its test's words. The R values themselves go into
tests/fixtures/pair_record_r.json.gz, so the forward-test range of the panel can be checked against
tools.reports.gate.forward_inside_range without the local results.

A pair with no record (E1L or E1U on BTCUSD, for example) is shown as "not tested".
"""

from __future__ import annotations

import gzip
import json
import math
import sys

import pandas as pd

from tools.presets import ROOT
from tools.reports import gate

TABLE = ROOT / "tests" / "fixtures" / "pair_record.json"
R_VALUES = ROOT / "tests" / "fixtures" / "pair_record_r.json.gz"
TARGET = ROOT / "mql5" / "Include" / "Neke" / "PairRecord.mqh"
HOURS = ROOT / "out" / "hours"
LAB = ROOT / "out" / "research"

ENGINE_NAMES = {
    "E1L": "range_breakout_london",
    "E1U": "range_breakout_us",
    "E2": "order_block",
    "E3": "supply_demand",
    "E5": "volume_profile",
    "E6": "overlap_scalper",
    "E7": "noise_area",
    "E8": "index_dip",
}
# the hours study's pairs at their current hours (docs/hours-check.md, "The current hours")
HOURS_PAIRS = [
    ("E1L", "XAUUSD"), ("E1L", "EURUSD"), ("E1L", "GBPUSD"), ("E1L", "USDJPY"), ("E1U", "XAUUSD"),
    ("E2", "XAUUSD"), ("E2", "EURUSD"), ("E2", "GBPUSD"), ("E2", "USDJPY"),
    ("E3", "XAUUSD"), ("E3", "EURUSD"), ("E3", "GBPUSD"), ("E3", "USDJPY"), ("E5", "USDJPY"),
]  # fmt: skip
FAILED = "failed the gate"


def summary(r: pd.Series) -> dict:
    r = r.astype(float).dropna()
    n = len(r)
    return {
        "trades": n,
        "pf": round(min(gate.profit_factor(r), 99.0), 4) if n else 0.0,
        "sum_r": round(float(r.sum()), 4),
        "avg_r": round(float(r.mean()), 6) if n else 0.0,
        "sd_r": round(float(r.std(ddof=1)), 6) if n > 1 else 0.0,
    }


def hours_r(slot: str, base: str) -> tuple[pd.Series, str] | None:
    parts = []
    for period in ("select", "holdout"):
        folder = HOURS / period / f"{slot.lower()}-{base.lower()}-now"
        if not (folder / "trades.csv").exists():
            return None
        parts.append(pd.to_numeric(gate.load_trades(folder)["r"], errors="coerce"))
    return pd.concat(parts, ignore_index=True), "Strategy Tester, 2023-01-02 to 2026-11-01 (docs/hours-check.md)"


def scalper_r(base: str) -> tuple[pd.Series, str] | None:
    parts = []
    for period in ("choose", "holdout"):
        file = LAB / period / f"scalp_always-{base}.parquet"
        if not file.exists():
            return None
        parts.append(pd.read_parquet(file)["r_net"])
    return pd.concat(parts, ignore_index=True), "research lab, 2023-02 to 2026-10 (docs/scalper.md)"


def noise_area_r(symbol: str) -> pd.Series:
    from tools.research import index_intraday as k1
    from tools.research import store

    bars, spec = store.load(symbol)
    g = k1.session_grid(bars, k1.SYMBOLS[symbol][0])
    t = k1.noise_area(g, float(spec["point"]))
    return t["ret"] / t["risk"]


def index_dip_r(symbol: str) -> pd.Series:
    from tools.research import daily_rules as k2
    from tools.research import store

    d = k2.broker_daily(symbol)
    rate = k2.financing_of(store.load(symbol)[1], float(d["close"].iloc[-1]))
    t = k2.dip_trades(d["close"], low=d["low"], stop_mult=k2.STOP_MULT, cost=d["cost"], financing=rate)
    return t["ret"] / t["risk"]


def build() -> tuple[list[dict], dict[str, list[float]]]:
    rows: list[dict] = []
    values: dict[str, list[float]] = {}

    def add(slot: str, base: str, r: pd.Series, source: str, verdict: str) -> None:
        key = f"{slot}-{base}"
        rows.append({"slot": slot, "engine": ENGINE_NAMES[slot], "base": base, **summary(r), "verdict": verdict,
                     "source": source})  # fmt: skip
        values[key] = [round(float(v), 6) for v in r.astype(float).dropna()]

    for slot, base in HOURS_PAIRS:
        got = hours_r(slot, base)
        if got is None:
            raise SystemExit(f"no hours-study journal for {slot} {base}: run `python -m tools.tester.hours` first")
        add(slot, base, got[0], got[1], FAILED)
    for base in ("XAUUSD", "BTCUSD"):
        got = scalper_r(base)
        if got is None:
            raise SystemExit(f"no lab trades for E6 {base} under {LAB}")
        add("E6", base, got[0], got[1], FAILED)
    k1_source = "eleventh search, broker M1 bars 2021-07 to 2026-12 (PRD B53)"
    add("E7", "USTEC", noise_area_r("USTECm"), k1_source, "not refuted")
    k2_source = "eleventh search, broker bars 2021-07 to 2026-12, with stop and swap (PRD B53)"
    add("E8", "USTEC", index_dip_r("USTECm"), k2_source, "passes B53")
    add("E8", "US500", index_dip_r("US500m"), k2_source, "not refuted")
    return rows, values


def load_table() -> list[dict]:
    return json.loads(TABLE.read_text())


def load_r_values() -> dict[str, list[float]]:
    with gzip.open(R_VALUES, "rt") as f:
        return json.load(f)


def _num(v: float) -> str:
    if math.isinf(v):
        return "99.0"
    text = f"{v:.6f}".rstrip("0")
    return text + "0" if text.endswith(".") else text


def render(rows: list[dict]) -> str:
    lines = [
        "//+------------------------------------------------------------------+",
        "//| PairRecord.mqh: each engine-symbol pair's tested record and its  |",
        "//| verdict, for the panel and the Report (PRD section 16 B54).      |",
        "//| GENERATED by `python -m tools.pairrecord mql5` from              |",
        "//| tests/fixtures/pair_record.json. Do not edit.                    |",
        "//+------------------------------------------------------------------+",
        "#ifndef NEKE_PAIR_RECORD_MQH",
        "#define NEKE_PAIR_RECORD_MQH",
        "",
        "//--- one pair's record: R is a trade's result over what it risked",
        "struct NkPairTested",
        "  {",
        "   int               trades;",
        "   double            pf;              // profit factor of the R values",
        "   double            sum_r;",
        "   double            avg_r;",
        "   double            sd_r;            // standard deviation of R (n - 1)",
        "   string            verdict;         // in its test's words",
        "  };",
        "",
        "//--- false when the pair was never tested; `engine` is the engine's name (NkReportRow, the journals)",
        "bool NkPairRecordFor(const string engine, const string base, NkPairTested &r)",
        "  {",
        "   r.trades = 0;",
        "   r.pf = 0.0;",
        "   r.sum_r = 0.0;",
        "   r.avg_r = 0.0;",
        "   r.sd_r = 0.0;",
        '   r.verdict = "";',
    ]
    for row in rows:
        lines += [
            f'   if(engine == "{row["engine"]}" && base == "{row["base"]}")   // {row["source"]}',
            "     {",
            f"      r.trades = {row['trades']};",
            f"      r.pf = {_num(row['pf'])};",
            f"      r.sum_r = {_num(row['sum_r'])};",
            f"      r.avg_r = {_num(row['avg_r'])};",
            f"      r.sd_r = {_num(row['sd_r'])};",
            f'      r.verdict = "{row["verdict"]}";',
            "      return(true);",
            "     }",
        ]
    lines += ["   return(false);", "  }", "", "#endif // NEKE_PAIR_RECORD_MQH", ""]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    what = argv[1] if len(argv) > 1 else ""
    if what == "table":
        rows, values = build()
        TABLE.write_text(json.dumps(rows, indent=1) + "\n")
        with gzip.open(R_VALUES, "wt") as f:
            json.dump(values, f, separators=(",", ":"))
        print(f"{TABLE.relative_to(ROOT)}: {len(rows)} pairs; R values in {R_VALUES.relative_to(ROOT)}")
    elif what != "mql5":
        print(__doc__)
        return 2
    TARGET.write_text(render(load_table()))
    print(f"{TARGET.relative_to(ROOT)} written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
