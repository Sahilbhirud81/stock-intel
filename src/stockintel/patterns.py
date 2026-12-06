"""Chart pattern detection on split-adjusted daily history. Rounding bottom only, so far.

A pattern here is a rule-based description of past prices. It is not a forecast.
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
