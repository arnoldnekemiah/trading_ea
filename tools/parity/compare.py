"""Compare decisions per bar: expected (the reference) against actual (the EA's DecisionDump, or the mirror).

Pass (PRD 9.1): identical signal / no-signal on every bar, and entry, SL and TP equal within one point; the time
exit equal to the second. Reasons are compared by their kind (the text before " (" or ":"), and reported apart:
a different reason on a bar where neither side trades is a finding, not a parity failure of the trade decisions.

Command line: python -m tools.parity.compare <dump-dir>   (the folder with the EA's *-params.json files)
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from tools.mirror import engines as en
from tools.mirror.indicators import BarCtx
from tools.parity import reference as ref
from tools.parity.presets import mirror_engine


def reason_kind(reason: str) -> str:
    text = str(reason)
    for sep in (" (", ":"):
        if sep in text:
            text = text.split(sep, maxsplit=1)[0]
    if text.startswith("breakout ") or text.startswith("order block "):
        return "signal"
    return text.strip()


@dataclass
class Comparison:
    bars: int = 0
    signals_expected: int = 0
    signals_actual: int = 0
    signal_mismatches: list[tuple] = field(default_factory=list)
    price_mismatches: list[tuple] = field(default_factory=list)
    reason_mismatches: list[tuple] = field(default_factory=list)
    missing_bars: int = 0

    @property
    def passed(self) -> bool:
        return self.bars > 0 and not self.signal_mismatches and not self.price_mismatches and self.missing_bars == 0

    def summary(self) -> str:
        return (
            f"{self.bars} bars, signals expected {self.signals_expected} / actual {self.signals_actual}, "
            f"signal mismatches {len(self.signal_mismatches)}, price mismatches {len(self.price_mismatches)}, "
            f"reason differences {len(self.reason_mismatches)}, missing bars {self.missing_bars}: "
            + ("PASS" if self.passed else "FAIL")
        )


def compare_decisions(expected: pd.DataFrame, actual: pd.DataFrame, point: float) -> Comparison:
    out = Comparison()
    act = actual.set_index("time_utc")
    for row in expected.itertuples(index=False):
        out.bars += 1
        if row.time_utc not in act.index:
            out.missing_bars += 1
            continue
        a = act.loc[row.time_utc]
        exp_sig, act_sig = int(row.signal), int(a["signal"])
        out.signals_expected += exp_sig
        out.signals_actual += act_sig
        if exp_sig != act_sig:
            out.signal_mismatches.append((row.time_utc, row.reason, a["reason"]))
            continue
        if exp_sig:
            bad = [
                name
                for name in ("entry", "sl", "tp")
                if abs(float(getattr(row, name)) - float(a[name])) > point * 1.000001
            ]
            if str(row.side) != str(a["side"]):
                bad.append("side")
            if int(row.expires_utc) != int(a["expires_utc"]):
                bad.append("expires")
            if bad:
                out.price_mismatches.append(
                    (
                        row.time_utc,
                        bad,
                        (row.side, row.entry, row.sl, row.tp, row.expires_utc),
                        (a["side"], a["entry"], a["sl"], a["tp"], a["expires_utc"]),
                    )
                )
        elif reason_kind(row.reason) != reason_kind(a["reason"]):
            out.reason_mismatches.append((row.time_utc, row.reason, a["reason"]))
    return out


def bars_to_ctx(bars: pd.DataFrame, tf_s: int) -> BarCtx:
    return BarCtx(
        tf_s=tf_s,
        t=bars.index.as_unit("s").asi8.tolist(),
        o=bars["open"].tolist(),
        h=bars["high"].tolist(),
        l=bars["low"].tolist(),
        c=bars["close"].tolist(),
        spread=[int(v) for v in bars["spread"].tolist()],
    )


def mirror_decisions(
    bars: pd.DataFrame,
    reference_name: str,
    timeframe: str,
    params: dict,
    base: str,
    digits: int,
    point: float,
    from_utc: int = 0,
    to_utc: int | None = None,
) -> pd.DataFrame:
    """The decisions of the Python mirror of the MQL5 engine, in the same shape as the reference's."""
    engine = mirror_engine(reference_name, timeframe, params)
    x = bars_to_ctx(bars, engine.tf_s)
    engine.prepare(x)
    spec = en.Spec(base, base, digits, point)
    rows = []
    for i in range(x.n):
        t = x.t[i]
        if t < from_utc or (to_utc is not None and t >= to_utc):
            continue
        d = engine.evaluate(x, i, en.bar_tick(x, i, spec), spec)
        if d.has_signal:
            rows.append((t, 1, en.side_name(d.side), d.entry, d.sl, d.tp, d.expires, d.reason))
        else:
            rows.append((t, 0, "", float("nan"), float("nan"), float("nan"), 0, d.reason))
    return pd.DataFrame(rows, columns=ref.DECISION_COLUMNS)


def read_dump_bars(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.index = pd.to_datetime(df["time_utc"], unit="s", utc=True)
    df["tick_volume"] = 0
    return df[["open", "high", "low", "close", "tick_volume", "spread"]]


def compare_dump(params_file: Path) -> Comparison:
    """One DecisionDump of the EA (its four files) against the reference run on the very same bars."""
    meta = json.loads(params_file.read_text())
    stem = params_file.name.removesuffix("-params.json")
    folder = params_file.parent
    bars = read_dump_bars(folder / f"{stem}-bars.csv")
    actual = pd.read_csv(folder / f"{stem}-decisions.csv", keep_default_na=False)
    for col in ("entry", "sl", "tp"):
        actual[col] = pd.to_numeric(actual[col], errors="coerce")
    actual["expires_utc"] = pd.to_numeric(actual["expires_utc"], errors="coerce").fillna(0).astype("int64")
    expected = ref.reference_decisions(
        bars,
        meta["reference"],
        meta["timeframe"],
        meta["params"],
        meta["base"],
        int(meta["digits"]),
        float(meta["point"]),
        int(meta["from_utc"]),
        int(meta["to_utc"]),
    )
    return compare_decisions(expected, actual, float(meta["point"]))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    folder = Path(argv[1])
    files = sorted(folder.glob("*-params.json"))
    if not files:
        print(f"no *-params.json in {folder}")
        return 2
    failed = 0
    for f in files:
        result = compare_dump(f)
        print(f"{f.name.removesuffix('-params.json')}: {result.summary()}")
        for item in (result.signal_mismatches + result.price_mismatches)[:10]:
            print("   ", item)
        failed += 0 if result.passed else 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
