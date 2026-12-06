"""Rule-based research action for a holding. Decision support only: nothing here places an order.

Rules, applied in this order (first match wins):
 1. No financial statements loaded                                   -> price-only view (see price_only)
 2. Fundamental score < 25, 3+ red flags, profit down two quarters
    running and price in a downtrend                                 -> EXIT (for review)
 3. 3+ red flags, or fundamental score < 35 with profit down two
    quarters running                                                 -> REDUCE
 4. Weight above the configured maximum per stock (only if set)      -> PARTIAL PROFIT BOOKING
 5. Fundamental score >= 65 and at most 1 red flag:
      price extended (RSI > 75 or 25% above 50 DMA)                  -> HOLD
      uptrend and within 5% of the 50 DMA                            -> ADD
      uptrend otherwise                                              -> ADD ON CORRECTION
      not in an uptrend                                              -> HOLD (no averaging down by rule)
 6. Otherwise HOLD, or HOLD WITH CAUTION when there are 2+ red flags,
    profit is down two quarters running, the price is in a downtrend,
    or the fundamental score is under 40.
A loss or a gain on the position is never an input. Price levels are derived from moving
averages, ATR and the 52-week range, and each is labelled with what it is.
"""
from __future__ import annotations

from . import fincalc as fc

ACTIONS = ["STRONG BUY CANDIDATE", "BUY ON CONFIRMATION", "ADD", "ADD ON CORRECTION", "HOLD", "HOLD WITH CAUTION",
           "PARTIAL PROFIT BOOKING", "REDUCE", "EXIT", "WAIT"]


def levels(t: dict) -> dict:
    """Price levels with their method. Empty when price history is too short."""
    c, d50, d200, atr = t.get("close"), t.get("dma_50"), t.get("dma_200"), t.get("atr_14")
    if not all(fc.ok(v) for v in (c, d50, d200, atr)):
        return {}
    low20, hi52 = t.get("low_20d"), t.get("high_52w")
    out = {
        "support": {"value": d50 if c > d50 else low20, "type": "Alert level",
                    "method": "50-day average" if c > d50 else "20-day low"},
        "technical_invalidation": {"value": d200 if c > d200 else (low20 - atr if fc.ok(low20) else None),
                                   "type": "Technical invalidation level",
                                   "method": "200-day average" if c > d200 else "20-day low minus 1 ATR"},
        "pullback_entry_zone": {"value": (d50, d50 + atr), "type": "Entry condition",
                                "method": "50-day average to 50-day average plus 1 ATR"},
    }
    if fc.ok(hi52):
        out["resistance"] = {"value": hi52, "type": "Alert level", "method": "52-week high"}
        if hi52 > c * 1.03:
            out["target_1"] = {"value": hi52, "type": "Target scenario", "method": "Return to the 52-week high"}
    return out


PRICE_ONLY_NOTE = ("Price-based view only: this company's financial statements are not loaded, so business quality, "
                   "debt and valuation have not been checked.")


def price_only(tech: dict, weight_pct: float | None = None, max_stock_weight_pct: float | None = None) -> dict:
    """Action from price, moving averages, crossovers and volume alone, used when no financial
    statements are loaded. Rules, first match wins:
      1. Not enough price history                                              -> WAIT
      2. Weight above the configured maximum per stock (only if set)           -> PARTIAL PROFIT BOOKING
      3. Downtrend with a recent death cross or selling volume                 -> REDUCE
      4. Downtrend otherwise                                                   -> HOLD WITH CAUTION
      5. Uptrend but stretched (RSI > 75 or 25% above the 50 DMA)              -> HOLD
      6. Uptrend, 50 DMA above 200 DMA, within 5% of the 50 DMA,
         and volume not showing selling                                        -> ADD
      7. Uptrend otherwise                                                     -> ADD ON CORRECTION
      8. Mixed trend with a recent death cross or selling volume               -> HOLD WITH CAUTION
      9. Mixed trend otherwise                                                 -> HOLD
    An ADD here means "the chart supports adding", never "the business has been checked".
    """
    c, d50, d200, rsi, trend = (tech.get(k) for k in ("close", "dma_50", "dma_200", "rsi_14", "trend"))
    lv = levels(tech)
    if not all(fc.ok(v) for v in (c, d50, d200)):
        return {"action": "WAIT", "basis": "None", "reasons": ["Not enough price history for any view."],
                "positives": [], "negatives": [], "levels": lv}
    pos, neg = [], []
    if trend == "Uptrend":
        pos.append("Price above its 50 and 200-day averages")
    elif trend == "Downtrend":
        neg.append("Price below its 50 and 200-day averages")
    golden, death = bool(tech.get("recent_golden_cross")), bool(tech.get("recent_death_cross"))
    if tech.get("ma_cross"):
        (pos if tech.get("ma_50_above_200") else neg).append(str(tech["ma_cross"]))
    bias = tech.get("volume_bias")
    if bias in ("Buying", "Selling"):
        (pos if bias == "Buying" else neg).append(str(tech.get("volume_signal")))
    if fc.ok(rsi):
        if rsi > 75:
            neg.append(f"RSI {rsi:.0f}: stretched")
        elif rsi < 30:
            neg.append(f"RSI {rsi:.0f}: weak momentum")
    hi = tech.get("high_52w")
    if fc.ok(hi) and c >= hi * 0.95:
        pos.append("Within 5% of its 52-week high")
    y = tech.get("chg_6m_pct")
    if fc.ok(y):
        (pos if y > 15 else neg if y < -15 else []).append(f"6-month price change {y:+.0f}%")
    extended = (fc.ok(rsi) and rsi > 75) or c > d50 * 1.25

    if fc.ok(max_stock_weight_pct) and fc.ok(weight_pct) and weight_pct > max_stock_weight_pct:
        action, why = "PARTIAL PROFIT BOOKING", f"Position is {weight_pct:.1f}% of the portfolio, above your {max_stock_weight_pct:.1f}% limit per stock."
    elif trend == "Downtrend" and (death or bias == "Selling"):
        action, why = "REDUCE", ("Downtrend confirmed by " + (" and ".join(filter(None, [
            "a recent death cross" if death else "", "selling volume" if bias == "Selling" else ""]))) +
            ". Check the business reason for the fall before acting.")
    elif trend == "Downtrend":
        action, why = "HOLD WITH CAUTION", "Price is in a downtrend. No adding while it is below both averages."
    elif trend == "Uptrend" and extended:
        action, why = "HOLD", "Uptrend, but the price is stretched; adding here means buying after a sharp run."
    elif trend == "Uptrend" and tech.get("ma_50_above_200") and c <= d50 * 1.05 and bias != "Selling":
        action, why = "ADD", ("Uptrend with the price close to its 50-day average" +
                              (", just after a golden cross" if golden else "") + ".")
    elif trend == "Uptrend":
        action, why = "ADD ON CORRECTION", "Uptrend; the chart supports adding on a pullback towards the 50-day average."
    elif death or bias == "Selling":
        action, why = "HOLD WITH CAUTION", "Mixed trend with a warning sign; see the negatives."
    else:
        action, why = "HOLD", "Mixed trend; nothing in the price supports adding or reducing."
    return {"action": action, "basis": "Price only", "reasons": [why, PRICE_ONLY_NOTE],
            "positives": pos, "negatives": neg, "levels": lv}


def decide(tech: dict, metrics: dict | None, flags: list[str], score: dict | None,
           weight_pct: float | None = None, max_stock_weight_pct: float | None = None) -> dict:
    if not metrics or not score:
        return price_only(tech, weight_pct, max_stock_weight_pct)
    fs, n_flags = score["fundamental_score"], len(flags)
    trend, rsi = tech.get("trend"), tech.get("rsi_14")
    c, d50 = tech.get("close"), tech.get("dma_50")
    np_down = bool(metrics.get("np_down_two_quarters"))
    pos, neg = [], list(flags)
    for label, key, good, bad in (("3-year revenue CAGR", "revenue_cagr_3y", 15, 5),
                                  ("3-year net profit CAGR", "net_profit_cagr_3y", 18, 5),
                                  ("ROE", "roe_pct", 18, 10), ("ROCE", "roce_pct", 18, 10)):
        v = metrics.get(key)
        if fc.ok(v):
            (pos if v >= good else neg if v < bad else []).append(f"{label} {v:.1f}%")
    pp = metrics.get("q_opm_change_yoy_pp")
    if fc.ok(pp):
        (pos if pp >= 1 else neg if pp <= -1 else []).append(f"Quarterly OPM {pp:+.1f} points year on year")
    if np_down:
        neg.append("Net profit down year on year for two quarters running")
    if trend == "Uptrend":
        pos.append("Price above 50 and 200-day averages")
    elif trend == "Downtrend":
        neg.append("Price below 50 and 200-day averages")
    extended = (fc.ok(rsi) and rsi > 75) or (fc.ok(c) and fc.ok(d50) and c > d50 * 1.25)

    if fs < 25 and n_flags >= 3 and np_down and trend == "Downtrend":
        action, why = "EXIT", ["Weak financials, three or more red flags, falling profit and a price downtrend together. "
                               "Review whether the original reason for owning it still holds before acting."]
    elif n_flags >= 3 or (fs < 35 and np_down):
        action, why = "REDUCE", [f"{n_flags} financial red flags" if n_flags >= 3 else
                                 "Low fundamental score with profit down two quarters running"]
    elif fc.ok(max_stock_weight_pct) and fc.ok(weight_pct) and weight_pct > max_stock_weight_pct:
        action, why = "PARTIAL PROFIT BOOKING", [f"Position is {weight_pct:.1f}% of the portfolio, above your "
                                                 f"{max_stock_weight_pct:.1f}% limit per stock."]
    elif fs >= 65 and n_flags <= 1:
        if extended:
            action, why = "HOLD", ["Strong financials, but the price is stretched; no addition while extended."]
        elif trend == "Uptrend" and fc.ok(c) and fc.ok(d50) and c <= d50 * 1.05:
            action, why = "ADD", ["Strong financials, uptrend, and price close to its 50-day average."]
        elif trend == "Uptrend":
            action, why = "ADD ON CORRECTION", ["Strong financials and uptrend; wait for a pullback towards the 50-day average."]
        else:
            action, why = "HOLD", ["Strong financials; price weakness without business deterioration. "
                                   "No averaging down by rule."]
    elif n_flags >= 2 or np_down or trend == "Downtrend" or fs < 40:
        action, why = "HOLD WITH CAUTION", ["Mixed evidence; see the negatives listed."]
    else:
        action, why = "HOLD", ["No evidence that supports changing the position."]
    why.append(f"Fundamental score {fs:.0f}/100, {n_flags} red flag(s), trend: {trend}.")
    return {"action": action, "basis": "Financials and price", "reasons": why, "positives": pos, "negatives": neg,
            "levels": levels(tech)}


def suggested_trim(quantity: int, weight_pct: float, max_stock_weight_pct: float) -> tuple[int, int]:
    """Shares to review for sale to bring the weight to the limit, and shares that would remain."""
    if weight_pct <= max_stock_weight_pct or quantity <= 1:
        return 0, quantity
    keep = max(1, int(quantity * max_stock_weight_pct / weight_pct))
    return quantity - keep, keep
