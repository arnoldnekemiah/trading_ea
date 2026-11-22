"""Risk-neutral pyramiding, the owner's dual-mode spec section 5 (2026-11-21), research only.

    python -m tools.research.pyramid        # out/research/pyramid.md, after `lab select` of spec_normal / spec_scalp

The old bot's backtester holds one position a symbol, so the scale-ins are replayed here, trade by trade, on the
recorded M1 bars with the backtester's own fill rules (bot.fills.resolve_bar_exit, managed_sl; the recorded spread;
the lab's slippage on stops and market exits). Each base trade is the walk-forward's out-of-sample trade of the lab
(the same trades the lab's result is made of), replayed twice: as it is, and with layers. Fixed before any run
(docs/strategy-search.md, fifth search):

  - a layer is added when a bar of the strategy's timeframe closes in the trade's favour, with tick volume above its
    20-bar average and RSI(7) not over 85 (under 15 for sells), at least SPACING_ATR x ATR beyond the last layer's
    entry;
  - before it is added, every layer's stop moves to the basket's break-even with the new layer included, plus the
    spread and the slippage ("locked profit >= the new layer's loss", the spec's free-roll lock); no add when that
    stop would not be below the bid (above the ask);
  - lots 1.0, 0.5, 0.25 of the first; normal mode up to 3 layers, the scalp 2; one stop and one target for all; the
    scalp basket closes at market when its profit reaches the first layer's target profit.

R is the basket's result over the first layer's risk. Swaps are left out of both replays (the comparison is the
point; the lab's own result includes them).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

from tools.research import lab
from tools.research import strategies as st

LAYERS = {"spec_normal": (1.0, 0.5, 0.25), "spec_scalp": (1.0, 0.5)}
SPACING_ATR = {"spec_normal": 1.0, "spec_scalp": 0.6}
FAMILIES = ("spec_normal", "spec_scalp", "spec_normal_raw", "spec_scalp_raw")


def mode(family: str) -> str:
    """spec_normal or spec_scalp (the *_raw families differ only in the spread rule)."""
    return family.removesuffix("_raw")


OUT = lab.OUT / "pyramid.md"


def lock_stop(side: int, layers: list[tuple[float, float]], price: float, lots: float, buffer: float) -> float:
    """The one stop for every layer once a layer of `lots` is added at `price`: the basket's break-even with it,
    `buffer` (spread + slippage) on the safe side. At that stop the locked profit of the earlier layers covers the
    new layer's loss: sum(l_k * (S - e_k) * side) >= lots * (price - S) * side."""
    total = sum(v for _, v in layers) + lots
    vwap = (sum(e * v for e, v in layers) + price * lots) / total
    return vwap + side * buffer


@dataclass
class Replay:
    r: float
    layers: int
    reason: str


def replay(
    side: int,
    entry: float,
    sl: float,
    tp: float,
    expires: pd.Timestamp,
    m1: pd.DataFrame,
    tf_feats: pd.DataFrame,
    tf_s: int,
    family: str,
    spec,
    slip: float,
    management,
    atr_of,
    pyramid: bool,
) -> Replay:
    """One base trade from its entry (the M1 bars from the entry's minute on), with or without layers."""
    from bot.domain import Side  # noqa: PLC0415
    from bot.fills import managed_sl, resolve_bar_exit  # noqa: PLC0415

    sd = Side.BUY if side > 0 else Side.SELL
    risk = abs(entry - sl)
    layers: list[tuple[float, float]] = [(entry, 1.0)]
    lots_plan = LAYERS[mode(family)]
    stop = sl
    target_money = abs(tp - entry) * 1.0
    o, h, lo, c = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    spr = m1["spread"].to_numpy(float) * spec.point
    ends = m1.index + pd.Timedelta(minutes=1)
    tf_close = tf_feats.index + pd.Timedelta(seconds=tf_s)

    def result(px: float, reason: str) -> Replay:
        pnl = sum(v * (px - e) * side for e, v in layers)
        return Replay(pnl / risk, len(layers), reason)

    for k in range(len(m1)):
        hit = resolve_bar_exit(sd, stop, tp, h[k], lo[k], spr[k], open_bid=o[k])
        if hit:
            px = hit.price - (side * slip if hit.reason != "tp" else 0.0)
            return result(px, hit.reason)
        close_px = c[k] if side > 0 else c[k] + spr[k]  # the closing side
        if ends[k] >= expires:
            return result(close_px - side * slip, "time")
        if mode(family) == "spec_scalp" and len(layers) > 1:
            if sum(v * (close_px - e) * side for e, v in layers) >= target_money:
                return result(close_px - side * slip, "basket")
        if management is not None:
            a = atr_of.at_ns(int(ends[k].as_unit("ns").value)) if management.trail_atr_mult else None
            trail = a * management.trail_atr_mult if a is not None and a == a else None
            new = managed_sl(sd, entry, sl, stop, close_px, management.breakeven_at_r, trail, None)
            if new is not None:
                stop = spec.round_price(new)
        if not pyramid or len(layers) >= len(lots_plan):
            continue
        j = tf_close.searchsorted(ends[k], side="right") - 1  # the strategy bar that has just closed, if any
        if j < 0 or tf_close[j] != ends[k]:
            continue
        f = tf_feats.iloc[j]
        favour = (f["close"] - f["open"]) * side > 0
        rsi_ok = f["rsi7"] <= 85 if side > 0 else f["rsi7"] >= 15
        a = f["atr"]
        price = c[k] + spr[k] if side > 0 else c[k]  # the opening side of the new layer
        price = price + side * slip
        far = (price - layers[-1][0]) * side >= SPACING_ATR[mode(family)] * a
        if not (favour and f["busy"] and rsi_ok and np.isfinite(a) and far):
            continue
        lots = lots_plan[len(layers)]
        new_stop = lock_stop(side, layers, price, lots, spr[k] + slip)
        new_stop = max(new_stop, stop) if side > 0 else min(new_stop, stop)
        bid_side = c[k] if side > 0 else c[k] + spr[k]
        if (bid_side - new_stop) * side <= spr[k]:
            continue  # the locked stop would sit in the spread: no add
        layers.append((price, lots))
        stop = spec.round_price(new_stop)
    return result((c[-1] if side > 0 else c[-1] + spr[-1]) - side * slip, "end of data")


def features(bars: pd.DataFrame) -> pd.DataFrame:
    """What the add rule reads on the strategy's bars (closed bars only)."""
    h, lo, c = (bars[k].to_numpy(float) for k in ("high", "low", "close"))
    vol = bars["tick_volume"].to_numpy(float)
    return pd.DataFrame(
        {
            "open": bars["open"].to_numpy(float),
            "close": c,
            "atr": st.atr(h, lo, c, 14),
            "rsi7": st.rsi(c, 7),
            "busy": vol > pd.Series(vol).rolling(20, min_periods=20).mean().to_numpy(),
        },
        index=bars.index,
    )


def run_symbol(family: str, symbol: str) -> pd.DataFrame:
    from bot.indicators import AtrAsOf  # noqa: PLC0415
    from bot.synthetic import resample  # noqa: PLC0415
    from research.data_io import load_bars, load_spec  # noqa: PLC0415

    trades = lab.load("choose", family, symbol)
    if trades.empty:
        return pd.DataFrame()
    oos = lab.walk_forward(trades)
    if oos.empty:
        return pd.DataFrame()
    spec = load_spec(symbol)
    slip = lab.SLIPPAGE[symbol] * spec.point
    m1_all = load_bars(symbol, "M1")
    m1_all = m1_all[m1_all.index < pd.Timestamp(lab.HOLDOUT_START)]
    grid = {p.key(): p for p in lab.GRIDS[family]}
    rows = []
    cache: dict = {}
    for _, t in oos.sort_values("open_time").iterrows():
        p = grid[t["key"]]
        tf_s = st.TF_SECONDS[p.tf]
        if tf_s not in cache:
            bars = resample(m1_all, tf_s)
            cache[tf_s] = (features(bars), AtrAsOf(bars, tf_s, 14))
        feats, atr_of = cache[tf_s]
        side = 1 if str(t["side"]).lower().endswith("buy") else -1
        start = pd.Timestamp(t["open_time"]).floor("1min")
        strategy, _ = st.build(p, symbol)
        strategy.symbol = symbol
        expires = pd.Timestamp(strategy.expiry(pd.Timestamp(t["open_time"]).to_pydatetime()))  # the mode's own exit
        a, b = m1_all.index.searchsorted(start), m1_all.index.searchsorted(expires + pd.Timedelta(minutes=1))
        m1 = m1_all.iloc[a:b]
        if m1.empty:
            continue
        args = (side, float(t["open_price"]), float(t["sl"]), float(t["tp"]), expires, m1, feats, tf_s, family)
        rest = (spec, slip, p.management, atr_of)
        base = replay(*args, *rest, pyramid=False)
        more = replay(*args, *rest, pyramid=True)
        rows.append(
            {
                "symbol": symbol,
                "open_time": t["open_time"],
                "lab_r": float(t["r_net"]),
                "r_base": base.r,
                "r_layers": more.r,
                "layers": more.layers,
                "reason": more.reason,
            }
        )
    return pd.DataFrame(rows)


def pf(r: pd.Series) -> float:
    loss = -r[r < 0].sum()
    return float(r[r > 0].sum() / loss) if loss > 0 else float("inf")


def report(results: dict[str, pd.DataFrame]) -> str:
    lines = [
        "# Pyramiding on the spec's trades (fifth search)",
        "",
        __doc__.split("\n\n", 2)[1].strip(),
        "",
        "| Mode | Symbol | Base trades | With added layers | R without | R with | PF without | PF with | "
        "Baskets with layers that closed below zero | Replay vs the lab (R without / lab R) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for family, df in results.items():
        if df.empty:
            continue
        for symbol, g in [*df.groupby("symbol"), ("all", df)]:
            added = g[g["layers"] > 1]
            below = int((added["r_layers"] < 0).sum())
            lines.append(
                f"| {family} | {symbol} | {len(g)} | {len(added)} | {g['r_base'].sum():+.1f} | "
                f"{g['r_layers'].sum():+.1f} | {pf(g['r_base']):.2f} | {pf(g['r_layers']):.2f} | "
                f"{below} of {len(added)} | {g['r_base'].sum():+.1f} / {g['lab_r'].sum():+.1f} |"
            )
    lines += ["", "R is the basket's result over the first layer's risk, before swaps.", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    results = {}
    for family in FAMILIES:
        parts = [run_symbol(family, s) for s in lab.symbols_of(family)]
        parts = [p for p in parts if not p.empty]
        results[family] = pd.concat(parts) if parts else pd.DataFrame()
        if not results[family].empty:
            results[family].to_parquet(lab.OUT / f"pyramid-{family}.parquet")
    OUT.write_text(report(results))
    print(OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
