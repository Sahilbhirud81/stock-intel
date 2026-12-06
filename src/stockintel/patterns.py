"""Chart pattern detection on split-adjusted daily history.

A pattern here is a rule-based description of past prices. It is not a forecast. Each detector
states its rules in its docstring and returns None when they are not all met.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STAGES = ["Early Formation", "Developing", "Near Breakout", "Breakout Confirmed",
          "Breakout (volume unconfirmed)", "Retest", "Failed Breakout"]


def rounding_bottom(df: pd.DataFrame, max_lookback: int = 280, min_base_days: int = 100) -> dict | None:
    """Detect a rounding bottom in the last `max_lookback` days, or return None.

    Rules (all must hold):
    1. Prior high (the neckline): highest close in the first 40% of the window.
    2. Base lasts at least `min_base_days` trading days from that high.
    3. Depth from neckline to base low is between 15% and 65%.
    4. The low sits in the middle of the base (25% to 75% of the way through), not at an edge.
    5. Rounded, not V-shaped: a convex parabola fits the 10-day average with R-squared >= 0.55,
       and at least 22% of base days closed in the lowest 15% of the base range.
    6. Price has recovered at least 20% of the base range (otherwise it is only a decline).
    """
    w = df.sort_values("date").tail(max_lookback).reset_index(drop=True)
    if len(w) < min_base_days + 20 or w["close"].isna().any():
        return None
    close, volume = w["close"], w["volume"]
    left = int(close.iloc[: int(len(w) * 0.4)].idxmax())
    neckline = float(close.iloc[left])
    if len(w) - left < min_base_days:
        return None
    seg_close = close.iloc[left:].reset_index(drop=True)
    seg_vol = volume.iloc[left:].reset_index(drop=True)
    seg_dates = w["date"].iloc[left:].reset_index(drop=True)
    smooth = seg_close.rolling(10, min_periods=1).mean()
    low_i = int(smooth.idxmin())
    base_low = float(seg_close.min())
    depth = 1 - base_low / neckline
    position = low_i / (len(seg_close) - 1)
    if not (0.15 <= depth <= 0.65) or not (0.25 <= position <= 0.75):
        return None

    after_low = seg_close.iloc[low_i:]
    above = after_low[after_low > neckline]
    breakout_i = int(above.index[0]) if len(above) else None
    cup_end = breakout_i if breakout_i is not None else len(seg_close) - 1
    cup = smooth.iloc[: cup_end + 1]
    if len(cup) < min_base_days * 0.8:
        return None
    x = np.linspace(0, 1, len(cup))
    a, b, c = np.polyfit(x, cup.values, 2)
    fitted = a * x * x + b * x + c
    ss_tot = float(((cup - cup.mean()) ** 2).sum())
    r2 = 1 - float(((cup.values - fitted) ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0
    span = neckline - base_low
    # A parabola spends about 39% of its time in the lowest 15% of its range; a V spends 15%.
    time_near_low = float((seg_close.iloc[: cup_end + 1] <= base_low + 0.15 * span).mean())
    last = float(seg_close.iloc[-1])
    recovered = (last - base_low) / span
    peak_recovery = (float(after_low.max()) - base_low) / span
    if a <= 0 or r2 < 0.55 or time_near_low < 0.22 or peak_recovery < 0.2:
        return None

    volume_confirmed, retest = False, "Not applicable"
    if breakout_i is None and recovered < 0.15:
        return None                      # price has fallen back to the lows: no pattern in force
    if breakout_i is None:
        stage = "Early Formation" if recovered < 0.5 else "Developing" if recovered < 0.85 else "Near Breakout"
    else:
        prior_avg = float(seg_vol.iloc[max(0, breakout_i - 20): breakout_i].mean())
        volume_confirmed = bool(prior_avg > 0 and seg_vol.iloc[breakout_i] >= 1.5 * prior_avg)
        since = seg_close.iloc[breakout_i + 1:]
        if last < neckline * 0.95:
            stage, retest = "Failed Breakout", "Failed"
        elif len(since) >= 3 and since.min() <= neckline * 1.03 and last <= neckline * 1.08:
            stage, retest = "Retest", "Back at the neckline and holding"
        else:
            retested = len(since) >= 3 and since.min() <= neckline * 1.03
            retest = "Retested earlier, now higher" if retested else "No retest yet"
            if volume_confirmed:
                stage = "Breakout Confirmed"
            elif last <= neckline * 1.03:
                stage = "Near Breakout"                 # barely above the neckline, volume did not confirm
            else:
                stage = "Breakout (volume unconfirmed)"

    half = len(cup) // 2
    mid_vol = float(seg_vol.iloc[max(0, low_i - 20): low_i + 20].mean())
    right_vol = float(seg_vol.iloc[half: cup_end + 1].tail(30).mean())
    volume_shape = min(1.0, right_vol / mid_vol / 1.3) if mid_vol > 0 else 0.0
    symmetry = max(0.0, 1 - abs(position - 0.5) / 0.25)
    confidence = 40 * min(r2, 1) + 20 * symmetry + 20 * min(1.0, time_near_low / 0.4) + 20 * volume_shape

    recent_low = float(w["low"].tail(20).min()) if "low" in w else float(seg_close.tail(20).min())
    target = neckline + span
    risk = last - recent_low
    return {
        "pattern": "Rounding Bottom", "stage": stage,
        "formation_date": seg_dates.iloc[0], "base_low_date": seg_dates.iloc[int(seg_close.idxmin())],
        "duration_days": int(cup_end + 1), "neckline": neckline, "base_low": base_low,
        "depth_pct": depth * 100, "recovered_pct": recovered * 100,
        "breakout_date": seg_dates.iloc[breakout_i] if breakout_i is not None else None,
        "breakout_price": float(seg_close.iloc[breakout_i]) if breakout_i is not None else None,
        "volume_confirmation": volume_confirmed, "retest_status": retest,
        "fit_r2": r2, "confidence": round(confidence, 1),
        "measured_target": target, "invalidation_level": recent_low,
        "risk_reward": (target - last) / risk if risk > 0 and target > last else None,
    }


# ---- other patterns ------------------------------------------------------------
# Common result keys: pattern, status ("Forming", "Near Breakout" or "Breakout"), date (when the
# pattern completed or was last confirmed), level (the price that matters), confidence 0-100.

def pivots(series: pd.Series, k: int = 5) -> tuple[list[int], list[int]]:
    """Positions of swing highs and swing lows: extremes of the k days on each side."""
    v = series.to_numpy(dtype=float)
    highs, lows = [], []
    for i in range(k, len(v) - k):
        window = v[i - k: i + k + 1]
        if v[i] == window.max() and (window == v[i]).sum() == 1:
            highs.append(i)
        if v[i] == window.min() and (window == v[i]).sum() == 1:
            lows.append(i)
    return highs, lows


def _status(last: float, level: float, near: float = 0.03) -> str:
    return "Breakout" if last > level else "Near Breakout" if last >= level * (1 - near) else "Forming"


def _result(name, w, status, level, confidence, **extra) -> dict:
    return {"pattern": name, "status": status, "date": w["date"].iloc[-1], "level": float(level),
            "confidence": round(float(max(0, min(100, confidence))), 1), **extra}


def double_bottom(df: pd.DataFrame, lookback: int = 160) -> dict | None:
    """Two swing lows within 3% of each other, 20 to 120 days apart, with a peak between them at
    least 10% above the lows; the second low is the latest swing low and price is above it."""
    w = df.sort_values("date").tail(lookback).reset_index(drop=True)
    if len(w) < 60:
        return None
    c = w["close"]
    _, lows = pivots(c)
    if len(lows) < 2:
        return None
    b, a = lows[-1], lows[-2]
    lo1, lo2 = c.iloc[a], c.iloc[b]
    if not (20 <= b - a <= 120) or abs(lo1 / lo2 - 1) > 0.03:
        return None
    peak = c.iloc[a:b + 1].max()
    floor = min(lo1, lo2)
    if peak < floor * 1.10 or c.iloc[b:].min() < floor * 0.99 or c.iloc[:a].max() < peak:
        return None                                  # needs a real bounce, a held low and a prior decline
    last = c.iloc[-1]
    return _result("Double Bottom", w, _status(last, peak), peak,
                   60 + 20 * (1 - abs(lo1 / lo2 - 1) / 0.03) + (20 if last > peak else 0),
                   target=float(peak + (peak - floor)), invalidation=float(floor))


def cup_and_handle(df: pd.DataFrame) -> dict | None:
    """A rounding-bottom cup that recovered to within 15% below its rim, followed by a handle:
    5 to 30 days drifting down 4% to 15% from the right-side high while staying in the upper
    half of the cup."""
    w = df.sort_values("date").reset_index(drop=True)
    if len(w) < 150:
        return None
    for handle in (30, 20, 10, 5):
        cup = rounding_bottom(w.iloc[:-handle])
        if not cup or cup["recovered_pct"] < 85 or cup["stage"] in ("Failed Breakout",):
            continue
        h = w["close"].iloc[-handle:]
        right_high = max(w["close"].iloc[-handle - 10:-handle].max(), h.iloc[0])
        pullback = 1 - h.min() / right_high
        mid = cup["base_low"] + 0.5 * (cup["neckline"] - cup["base_low"])
        if 0.04 <= pullback <= 0.15 and h.min() > mid:
            level = max(right_high, cup["neckline"])
            return _result("Cup and Handle", w, _status(h.iloc[-1], level), level, cup["confidence"],
                           target=float(level + (cup["neckline"] - cup["base_low"])), invalidation=float(h.min()),
                           handle_days=handle)
    return None


def ascending_triangle(df: pd.DataFrame, lookback: int = 60) -> dict | None:
    """Over 60 days: at least 3 swing highs within 2.5% of the top (flat resistance) and swing
    lows that rise by 4% or more."""
    w = df.sort_values("date").tail(lookback).reset_index(drop=True)
    if len(w) < lookback:
        return None
    highs, lows = pivots(w["high"], 3)[0], pivots(w["low"], 3)[1]
    if len(highs) < 3 or len(lows) < 2:
        return None
    top = w["high"].iloc[highs].max()
    touches = sum(1 for i in highs if w["high"].iloc[i] >= top * 0.975)
    low_values = w["low"].iloc[lows]
    if touches < 3 or low_values.iloc[-1] < low_values.iloc[0] * 1.04 or not low_values.is_monotonic_increasing:
        return None
    return _result("Ascending Triangle", w, _status(w["close"].iloc[-1], top), top, 50 + 10 * touches,
                   invalidation=float(low_values.iloc[-1]))


def symmetrical_triangle(df: pd.DataFrame, lookback: int = 60) -> dict | None:
    """Over 60 days: at least 2 swing highs each lower than the one before (down 3%+ in all), at
    least 2 swing lows each higher (up 3%+ in all), and the last 15 days' range under 60% of the
    first 15 days' range."""
    w = df.sort_values("date").tail(lookback).reset_index(drop=True)
    if len(w) < lookback:
        return None
    first = w["high"].iloc[:15].max() - w["low"].iloc[:15].min()
    last = w["high"].iloc[-15:].max() - w["low"].iloc[-15:].min()
    hi = w["high"].iloc[pivots(w["high"], 3)[0]]
    lo = w["low"].iloc[pivots(w["low"], 3)[1]]
    if first <= 0 or last / first >= 0.6 or len(hi) < 2 or len(lo) < 2:
        return None
    if not (hi.is_monotonic_decreasing and lo.is_monotonic_increasing) \
            or hi.iloc[-1] > hi.iloc[0] * 0.97 or lo.iloc[-1] < lo.iloc[0] * 1.03:
        return None
    level = w["high"].iloc[-15:].max()
    return _result("Symmetrical Triangle", w, _status(w["close"].iloc[-1], level, 0.02), level,
                   60 + 30 * (1 - last / first), invalidation=float(w["low"].iloc[-15:].min()))


def bull_flag(df: pd.DataFrame) -> dict | None:
    """A pole of 20% or more within 15 days, then 5 to 15 days that give back no more than 38%
    of the pole, in a range no wider than 12%."""
    w = df.sort_values("date").tail(45).reset_index(drop=True)
    if len(w) < 45:
        return None
    c = w["close"]
    for flag in range(15, 4, -1):
        top_i = len(c) - flag - 1
        pole = c.iloc[max(0, top_i - 15): top_i + 1]
        rise = c.iloc[top_i] / pole.min() - 1
        f = c.iloc[top_i:]
        if rise >= 0.20 and c.iloc[top_i] == pole.max() and f.max() <= c.iloc[top_i] * 1.02 \
                and (c.iloc[top_i] - f.min()) <= 0.38 * (c.iloc[top_i] - pole.min()) and f.max() / f.min() - 1 <= 0.12:
            level = f.max()
            return _result("Bullish Flag", w, _status(c.iloc[-1], level * 0.999, 0.03), level, 50 + min(40, rise * 100),
                           invalidation=float(f.min()), pole_rise_pct=float(rise * 100))
    return None


def flat_base(df: pd.DataFrame) -> dict | None:
    """25 to 60 days in a range no wider than 12%, after a rise of 20% or more in the 60 days
    before it. Reported as Rectangle Breakout once the close is above the range."""
    w = df.sort_values("date").reset_index(drop=True)
    for base in (60, 40, 25):
        if len(w) < base + 62:
            continue
        b = w["close"].iloc[-base - 1:-1]
        prior = w["close"].iloc[-base - 61:-base - 1]
        if b.max() / b.min() - 1 <= 0.12 and b.iloc[0] / prior.min() - 1 >= 0.20:
            last, level = w["close"].iloc[-1], b.max()
            name = "Rectangle Breakout" if last > level else "Flat Base"
            return _result(name, w, _status(last, level), level, 60 + (12 - (b.max() / b.min() - 1) * 100) * 2,
                           invalidation=float(b.min()), base_days=base)
    return None


def higher_highs_lows(df: pd.DataFrame, lookback: int = 120) -> dict | None:
    """The last three swing highs and the last three swing lows each rise in turn."""
    w = df.sort_values("date").tail(lookback).reset_index(drop=True)
    highs, lows = pivots(w["close"])
    if len(highs) < 3 or len(lows) < 3:
        return None
    h, l = w["close"].iloc[highs[-3:]].tolist(), w["close"].iloc[lows[-3:]].tolist()
    if not (h[0] < h[1] < h[2] and l[0] < l[1] < l[2]) or w["close"].iloc[-1] < l[2]:
        return None
    return _result("Higher Highs and Higher Lows", w, _status(w["close"].iloc[-1], h[2]), h[2], 70,
                   invalidation=float(l[2]))


def inverse_head_shoulders(df: pd.DataFrame, lookback: int = 160) -> dict | None:
    """Three successive swing lows where the middle one is at least 5% below both others and the
    two outer lows are within 6% of each other. Neckline = higher of the two peaks between them."""
    w = df.sort_values("date").tail(lookback).reset_index(drop=True)
    c = w["close"]
    _, lows = pivots(c)
    if len(lows) < 3:
        return None
    a, b, d = lows[-3:]
    ls, head, rs = c.iloc[a], c.iloc[b], c.iloc[d]
    if head > min(ls, rs) * 0.95 or abs(ls / rs - 1) > 0.06 or c.iloc[d:].min() < rs * 0.99:
        return None
    neckline = max(c.iloc[a:b + 1].max(), c.iloc[b:d + 1].max())
    return _result("Inverse Head and Shoulders", w, _status(c.iloc[-1], neckline), neckline,
                   60 + 30 * (1 - abs(ls / rs - 1) / 0.06), target=float(neckline + (neckline - head)),
                   invalidation=float(rs))


DETECTORS = [cup_and_handle, double_bottom, inverse_head_shoulders, ascending_triangle, symmetrical_triangle,
             bull_flag, flat_base, higher_highs_lows]


def detect_all(df: pd.DataFrame) -> list[dict]:
    """Every pattern (other than the rounding bottom) whose rules are met, most confident first."""
    found = []
    for detector in DETECTORS:
        try:
            hit = detector(df)
        except Exception:
            hit = None                       # a detector failing on odd data must not stop the scan
        if hit:
            found.append(hit)
    return sorted(found, key=lambda r: r["confidence"], reverse=True)
