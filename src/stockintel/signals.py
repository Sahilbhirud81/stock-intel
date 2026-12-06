"""Moving-average crossover and volume signals for one instrument (split-adjusted daily history).

Golden cross: the 50-day average moves above the 200-day average. Death cross: the reverse.
These describe what the price has already done. They are not forecasts, and crossovers
often arrive late and sometimes reverse.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import technicals

RECENT_DAYS = 30            # a cross counts as "recent" for this many trading days
VOLUME_SURGE = 2.0          # day's volume against the average of the 20 days before it


def _last_cross(fast: pd.Series, slow: pd.Series) -> tuple[int | None, int | None]:
    """Row positions of the most recent upward and downward cross of fast over slow."""
    above = (fast > slow).where(fast.notna() & slow.notna())
    prev = above.shift(1)
    up = np.flatnonzero(((above == True) & (prev == False)).to_numpy())      # noqa: E712
    down = np.flatnonzero(((above == False) & (prev == True)).to_numpy())    # noqa: E712
    return (int(up[-1]) if len(up) else None), (int(down[-1]) if len(down) else None)


def analyse(one: pd.DataFrame) -> dict:
    """Signals from one instrument's adjusted history. Empty dict when history is too short."""
    one = one.sort_values("date").reset_index(drop=True)
    if len(one) < 201:
        return {}
    c, v, dates, n = one["close"], one["volume"], one["date"], len(one)
    d50, d200 = technicals.sma(c, 50), technicals.sma(c, 200)
    up, down = _last_cross(d50, d200)
    out: dict = {"ma_50_above_200": bool(d50.iloc[-1] > d200.iloc[-1])}
    out["golden_cross_date"] = dates.iloc[up] if up is not None else None
    out["death_cross_date"] = dates.iloc[down] if down is not None else None
    last, kind = max(((up, "Golden cross"), (down, "Death cross")), key=lambda t: -1 if t[0] is None else t[0])
    if last is None:
        out["ma_cross"] = "50 DMA above 200 DMA (no cross in stored history)" if out["ma_50_above_200"] \
            else "50 DMA below 200 DMA (no cross in stored history)"
        out["ma_cross_days_ago"] = None
    else:
        ago = n - 1 - last
        out["ma_cross_days_ago"] = ago
        out["ma_cross"] = f"{kind} {ago} trading days ago" if ago <= RECENT_DAYS else \
            ("50 DMA above 200 DMA" if kind == "Golden cross" else "50 DMA below 200 DMA") + f" since {dates.iloc[last]}"
    out["recent_golden_cross"] = bool(up is not None and (down is None or up > down) and n - 1 - up <= RECENT_DAYS)
    out["recent_death_cross"] = bool(down is not None and (up is None or down > up) and n - 1 - down <= RECENT_DAYS)
    gap = (d50.iloc[-1] / d200.iloc[-1] - 1) * 100
    gap_before = (d50.iloc[-11] / d200.iloc[-11] - 1) * 100 if pd.notna(d200.iloc[-11]) else np.nan
    out["ma_gap_pct"] = float(gap)
    # Not crossed yet, 50 DMA within 2% below the 200 DMA and closing in over the last 10 days.
    out["approaching_golden_cross"] = bool(-2 <= gap < 0 and pd.notna(gap_before) and gap > gap_before)
    pu, pd_ = _last_cross(c, d200)
    out["price_crossed_above_200_date"] = dates.iloc[pu] if pu is not None and (pd_ is None or pu > pd_) else None

    # Volume: surges in the last 5 days, and whether volume is heavier on up days or down days.
    base = technicals.sma(v, 20).shift(1)
    ratio = v / base
    chg = c.pct_change()
    tail = pd.DataFrame({"ratio": ratio, "chg": chg, "date": dates}).tail(5)
    surge_up = tail[(tail["ratio"] >= VOLUME_SURGE) & (tail["chg"] > 0)]
    surge_down = tail[(tail["ratio"] >= VOLUME_SURGE) & (tail["chg"] < 0)]
    last20 = pd.DataFrame({"v": v, "chg": chg}).tail(20)
    up_vol, down_vol = last20.loc[last20["chg"] > 0, "v"].sum(), last20.loc[last20["chg"] < 0, "v"].sum()
    out["up_down_volume_ratio"] = float(up_vol / down_vol) if down_vol > 0 else None
    if len(surge_up) and not len(surge_down):
        out["volume_signal"] = f"Buying surge: {surge_up['ratio'].max():.1f}x volume on a rising day ({surge_up['date'].iloc[-1]})"
    elif len(surge_down) and not len(surge_up):
        out["volume_signal"] = f"Selling surge: {surge_down['ratio'].max():.1f}x volume on a falling day ({surge_down['date'].iloc[-1]})"
    elif len(surge_up) and len(surge_down):
        out["volume_signal"] = "Heavy volume both ways in the last 5 days"
    elif out["up_down_volume_ratio"] is not None and out["up_down_volume_ratio"] >= 1.5:
        out["volume_signal"] = "Heavier volume on rising days (20 days)"
    elif out["up_down_volume_ratio"] is not None and out["up_down_volume_ratio"] <= 0.67:
        out["volume_signal"] = "Heavier volume on falling days (20 days)"
    else:
        out["volume_signal"] = "Nothing unusual"
    out["volume_bias"] = ("Buying" if out["volume_signal"].startswith(("Buying", "Heavier volume on rising")) else
                          "Selling" if out["volume_signal"].startswith(("Selling", "Heavier volume on falling")) else "Neutral")
    return out
