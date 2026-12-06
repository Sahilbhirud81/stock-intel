"""Financial formulas with explicit handling of missing, zero, negative and sign-changing values.

Every function returns None when the result is not available or not meaningful.
`why()` says which: "N/A" (input missing) or "N/M" (not meaningful, e.g. negative base).
Missing data is never treated as good data.
"""
from __future__ import annotations

import math


def ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def growth(current, previous) -> float | None:
    """((current / previous) - 1) x 100. Not meaningful when the base is zero or negative."""
    if not ok(current) or not ok(previous) or previous <= 0:
        return None
    return (current / previous - 1) * 100


def why(current, previous) -> str:
    """Label for a growth figure that could not be computed."""
    if not ok(current) or not ok(previous):
        return "N/A"
    return "N/M" if previous <= 0 else ""


def cagr(ending, beginning, years) -> float | None:
    """((ending / beginning) ^ (1 / years) - 1) x 100. Needs both values positive."""
    if not ok(ending) or not ok(beginning) or not years or years <= 0 or beginning <= 0 or ending <= 0:
        return None
    return ((ending / beginning) ** (1 / years) - 1) * 100


def margin(numerator, revenue) -> float | None:
    """(numerator / revenue) x 100, e.g. OPM = operating profit / revenue."""
    if not ok(numerator) or not ok(revenue) or revenue <= 0:
        return None
    return numerator / revenue * 100


def points_change(current_pct, previous_pct) -> float | None:
    """Change between two percentages, in percentage points (not percent growth)."""
    if not ok(current_pct) or not ok(previous_pct):
        return None
    return current_pct - previous_pct


def ratio(numerator, denominator) -> float | None:
    if not ok(numerator) or not ok(denominator) or denominator <= 0:
        return None
    return numerator / denominator


def average(a, b) -> float | None:
    if ok(a) and ok(b):
        return (a + b) / 2
    return a if ok(a) else b if ok(b) else None


def roe(net_profit, equity_now, equity_prev=None) -> float | None:
    """Net profit / average shareholders' equity x 100. Not meaningful on negative equity."""
    r = ratio(net_profit, average(equity_now, equity_prev))
    return r * 100 if r is not None else None


def roce(ebit, capital_now, capital_prev=None) -> float | None:
    """EBIT / average capital employed x 100, capital employed = equity + borrowings."""
    r = ratio(ebit, average(capital_now, capital_prev))
    return r * 100 if r is not None else None


def ladder(value, steps: list[tuple[float, float]]) -> float:
    """Score from thresholds, highest first: [(threshold, points), ...]. Missing scores zero."""
    if not ok(value):
        return 0.0
    for threshold, points in steps:
        if value >= threshold:
            return points
    return 0.0
