"""Technical indicators on one instrument's daily history (columns: high, low, close, volume)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain, loss = wilder(delta.clip(lower=0), n), wilder(-delta.clip(upper=0), n)
    out = 100 - 100 / (1 + gain / loss)
    return out.where(loss != 0, 100.0).where(gain.notna())


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = close.ewm(span=fast, adjust=False, min_periods=slow).mean() - \
           close.ewm(span=slow, adjust=False, min_periods=slow).mean()
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame({"macd": line, "macd_signal": sig, "macd_hist": line - sig})


def true_range(df: pd.DataFrame) -> pd.Series:
    prev = df["close"].shift(1)
    return pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()],
                     axis=1).max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    return wilder(true_range(df), n)


def adx(df: pd.DataFrame, n: int = 14) -> pd.Series:
    up, down = df["high"].diff(), -df["low"].diff()
    plus = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=df.index)
    minus = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=df.index)
    tr = wilder(true_range(df), n)
    pdi, mdi = 100 * wilder(plus, n) / tr, 100 * wilder(minus, n) / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return wilder(dx, n)


def snapshot(df: pd.DataFrame) -> dict:
    """Latest indicator values. Anything without enough history is None, never a guess."""
    df = df.sort_values("date").reset_index(drop=True)
    close = df["close"]
    m = macd(close)
    mid, sd = sma(close, 20), close.rolling(20, min_periods=20).std()
    year = df.tail(250)
    vol20 = sma(df["volume"], 20)
    values = {
        "price_date": df["date"].iloc[-1], "close": close.iloc[-1], "history_days": len(df),
        "dma_20": mid.iloc[-1], "dma_50": sma(close, 50).iloc[-1],
        "dma_100": sma(close, 100).iloc[-1], "dma_200": sma(close, 200).iloc[-1],
        "rsi_14": rsi(close).iloc[-1], "macd": m["macd"].iloc[-1], "macd_signal": m["macd_signal"].iloc[-1],
        "adx_14": adx(df).iloc[-1], "atr_14": atr(df).iloc[-1],
        "bb_upper": (mid + 2 * sd).iloc[-1], "bb_lower": (mid - 2 * sd).iloc[-1],
        "avg_volume_20": vol20.iloc[-1], "volume": df["volume"].iloc[-1],
        "volume_ratio": (df["volume"] / vol20).iloc[-1],
        "low_20d": df["low"].tail(20).min() if len(df) >= 20 else None,
        "high_20d": df["high"].tail(20).max() if len(df) >= 20 else None,
        "high_52w": year["high"].max() if len(df) >= 250 else None,
        "low_52w": year["low"].min() if len(df) >= 250 else None,
    }
    for days, name in ((1, "chg_1d_pct"), (5, "chg_1w_pct"), (21, "chg_1m_pct"), (63, "chg_3m_pct"),
                       (126, "chg_6m_pct"), (250, "chg_1y_pct")):
        values[name] = (close.iloc[-1] / close.iloc[-1 - days] - 1) * 100 if len(df) > days else None
    return {k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in values.items()}


def trend_label(s: dict) -> str:
    c, d50, d200 = s.get("close"), s.get("dma_50"), s.get("dma_200")
    if c is None or d50 is None or d200 is None:
        return "Insufficient history"
    if c > d50 > d200:
        return "Uptrend"
    if c < d50 < d200:
        return "Downtrend"
    if c > d200:
        return "Above 200 DMA, mixed"
    return "Below 200 DMA, mixed"
