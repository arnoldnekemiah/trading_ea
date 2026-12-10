"""Line-by-line Python mirror of mql5/Include/Neke/Indicators.mqh and the bar context of Bars.mqh.

NA (the MQL5 NK_NA) is float("nan") here. See tools/mirror/clock.py for why this mirror exists.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

NA = float("nan")
HTF_NONE, HTF_H1, HTF_H4 = 0, 1, 2
HTF_PERIOD = 50


def is_na(v: float) -> bool:
    return v != v or math.isinf(v)


@dataclass
class BarCtx:
    """CBarCtx: bid OHLC with UTC open times (Unix seconds), oldest first."""

    tf_s: int
    t: list[int]
    o: list[float]
    h: list[float]
    l: list[float]  # noqa: E741  (the MQL5 name)
    c: list[float]
    spread: list[int]
    atr: list[float] = field(default_factory=list)
    ema: list[float] = field(default_factory=list)
    ema2: list[float] = field(default_factory=list)  # E6: the slow EMA
    htf: list[float] = field(default_factory=list)
    pct: list[float] = field(default_factory=list)
    sh: list[float] = field(default_factory=list)
    sl: list[float] = field(default_factory=list)
    impulse: list[bool] = field(default_factory=list)
    v: list[float] = field(default_factory=list)  # tick volume (E7's VWAP)
    point: float = 0.0  # the symbol's point (E7 prices a recorded spread with it)
    # E7, the noise area (PRD 16 B55): see NoiseArea.mqh
    ns_of: list[int] = field(default_factory=list)
    ns_min: list[int] = field(default_factory=list)
    ns_close_utc: list[int] = field(default_factory=list)
    na_upper: list[float] = field(default_factory=list)
    na_lower: list[float] = field(default_factory=list)
    na_vwap: list[float] = field(default_factory=list)
    na_price: list[float] = field(default_factory=list)
    na_side: list[int] = field(default_factory=list)
    na_why: list[int] = field(default_factory=list)
    na_since: list[int] = field(default_factory=list)
    # E8, the index dip (PRD 16 B55): see IndexDip.mqh
    dc_of: list[int] = field(default_factory=list)
    dc_rsi: list[float] = field(default_factory=list)
    dc_trend: list[float] = field(default_factory=list)
    dc_exit: list[float] = field(default_factory=list)
    dc_usual: list[float] = field(default_factory=list)
    dc_opens: list[bool] = field(default_factory=list)
    dc_why: list[int] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.t)

    def lower_bound(self, when: int) -> int:
        lo, hi = 0, self.n
        while lo < hi:
            mid = (lo + hi) // 2
            if self.t[mid] < when:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def upper_bound(self, when: int) -> int:
        lo, hi = 0, self.n
        while lo < hi:
            mid = (lo + hi) // 2
            if self.t[mid] <= when:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def max_high(self, a: int, b_excl: int) -> float:
        v = -math.inf
        for k in range(a, b_excl):
            if self.h[k] > v:
                v = self.h[k]
        return v

    def min_low(self, a: int, b_excl: int) -> float:
        v = math.inf
        for k in range(a, b_excl):
            if self.l[k] < v:
                v = self.l[k]
        return v


def true_range(x: BarCtx, i: int) -> float:
    hl = x.h[i] - x.l[i]
    if i == 0:
        return hl
    a = abs(x.h[i] - x.c[i - 1])
    b = abs(x.l[i] - x.c[i - 1])
    return max(hl, max(a, b))


def atr(x: BarCtx, period: int) -> list[float]:
    out = [NA] * x.n
    prev = 0.0
    for i in range(x.n):
        tr = true_range(x, i)
        v = tr if i == 0 else prev + (tr - prev) / period
        prev = v
        out[i] = v if i + 1 >= period else NA
    return out


def ema_of(src: list[float], period: int) -> list[float]:
    count = len(src)
    out = [NA] * count
    alpha = 2.0 / (period + 1.0)
    prev = 0.0
    for i in range(count):
        v = src[i] if i == 0 else prev + alpha * (src[i] - prev)
        prev = v
        out[i] = v if i + 1 >= period else NA
    return out


def atr_percentile(a: list[float], lookback: int) -> list[float]:
    count = len(a)
    out = [NA] * count
    min_periods = max(lookback // 4, 5)
    for i in range(count):
        if is_na(a[i]):
            continue
        start = max(0, i - lookback + 1)
        have = less = equal = 0
        cur = a[i]
        for k in range(start, i + 1):
            if is_na(a[k]):
                continue
            have += 1
            if a[k] < cur:
                less += 1
            elif a[k] == cur:
                equal += 1
        if have < min_periods:
            continue
        rank = less + (equal + 1) / 2.0
        out[i] = rank / have * 100.0
    return out


def confirmed_swings(x: BarCtx, k: int) -> tuple[list[float], list[float]]:
    sh, sl = [NA] * x.n, [NA] * x.n
    last_h, last_l = NA, NA
    for t in range(x.n):
        j = t - k
        if j - k >= 0:
            hi, lo = -math.inf, math.inf
            for q in range(j - k, j + k + 1):
                if x.h[q] > hi:
                    hi = x.h[q]
                if x.l[q] < lo:
                    lo = x.l[q]
            if x.h[j] == hi:
                last_h = x.h[j]
            if x.l[j] == lo:
                last_l = x.l[j]
        sh[t] = last_h
        sl[t] = last_l
    return sh, sl


def htf_trend(x: BarCtx, rule: int) -> list[float]:
    out = [0.0] * x.n
    if rule == HTF_NONE or x.n == 0:
        return out
    freq = 3600 if rule == HTF_H1 else 4 * 3600
    bucket: list[int] = []
    last: list[float] = []
    for i in range(x.n):
        b = x.t[i] - (x.t[i] % freq)
        if not bucket or bucket[-1] != b:
            bucket.append(b)
            last.append(x.c[i])
        else:
            last[-1] = x.c[i]
    e = ema_of(last, HTF_PERIOD)
    m = len(bucket)
    j = -1
    for i in range(x.n):
        close_t = x.t[i] + x.tf_s
        while j + 1 < m and bucket[j + 1] + freq <= close_t:
            j += 1
        if j < 0 or is_na(e[j]):
            continue
        if last[j] > e[j]:
            out[i] = 1.0
        elif last[j] < e[j]:
            out[i] = -1.0
    return out


def htf_bars(rule: int, tf_s: int) -> int:
    if rule == HTF_NONE or tf_s <= 0:
        return 0
    freq = 3600 if rule == HTF_H1 else 4 * 3600
    return 3 * HTF_PERIOD * freq // tf_s


def htf_block(rule: int, side: int, value: float) -> str:
    if rule == HTF_NONE:
        return ""
    name = "H1" if rule == HTF_H1 else "H4"
    if value == 0.0:
        return name + " trend warming up"
    if int(value) == side:
        return ""
    return "against the " + name + " trend"


def vol_ratio(a: list[float]) -> float:
    vals = [v for v in a if not is_na(v)]
    m = len(vals)
    if m == 0:
        return 0.0
    current = vals[-1]
    vals.sort()
    median = vals[m // 2] if m % 2 == 1 else (vals[m // 2 - 1] + vals[m // 2]) / 2.0
    if not median > 0:
        return 0.0
    return round(current / median, 3)


def atr_as_of(x: BarCtx, a: list[float], when_utc: int) -> float:
    j = x.upper_bound(when_utc - x.tf_s) - 1
    if j < 0 or j >= x.n:
        return NA
    return a[j]
