import numpy as np
import pandas as pd
import pytest

from stockintel import indices, patterns, scan, sectors


def frame(closes, volume=None):
    c = pd.Series(closes, dtype=float)
    dates = pd.bdate_range("2025-10-01", periods=len(c)).strftime("%Y-%m-%d")
    v = pd.Series(volume if volume is not None else [1000.0] * len(c), dtype=float)
    return pd.DataFrame({"date": dates, "open": c, "high": c * 1.01, "low": c * 0.99, "close": c,
                         "prev_close": c.shift(1), "volume": v, "turnover": c * v * 1e4})


def u_shape(n=220, top=100.0, bottom=65.0, end_level=1.0):
    """Lead-in rise to `top`, then a smooth U back to end_level of the way up."""
    lead = np.linspace(top * 0.8, top, 30)
    x = np.linspace(-1, np.sqrt(end_level), n)
    return list(lead) + list(bottom + (top - bottom) * x ** 2)


# ---- rounding bottom -------------------------------------------------------

def test_rounding_bottom_detected_and_measured():
    rb = patterns.rounding_bottom(frame(u_shape(end_level=0.9)))
    assert rb is not None and rb["stage"] == "Near Breakout"
    assert rb["neckline"] == pytest.approx(100, abs=0.5) and rb["base_low"] == pytest.approx(65, abs=0.5)
    assert rb["depth_pct"] == pytest.approx(35, abs=1)
    assert rb["measured_target"] == pytest.approx(135, abs=1)
    assert rb["fit_r2"] > 0.9 and 0 <= rb["confidence"] <= 100


def test_rounding_bottom_stages_by_recovery():
    assert patterns.rounding_bottom(frame(u_shape(end_level=0.35)))["stage"] == "Early Formation"
    assert patterns.rounding_bottom(frame(u_shape(end_level=0.7)))["stage"] == "Developing"


def test_breakout_needs_volume_confirmation():
    closes = u_shape(end_level=1.0)[:-1] + [103.0, 104.0]
    quiet = patterns.rounding_bottom(frame(closes))
    assert quiet["stage"] == "Breakout (volume unconfirmed)" and quiet["volume_confirmation"] is False
    vol = [1000.0] * len(closes)
    vol[-2] = 3000.0
    loud = patterns.rounding_bottom(frame(closes, vol))
    assert loud["stage"] == "Breakout Confirmed" and loud["breakout_price"] == 103.0


def test_stage_far_above_neckline_is_not_a_retest():
    closes = u_shape(end_level=1.0)[:-1] + [103.0, 101.0, 110.0, 125.0, 140.0]
    rb = patterns.rounding_bottom(frame(closes))
    assert rb["stage"] == "Breakout (volume unconfirmed)" and rb["retest_status"] == "Retested earlier, now higher"
    back = patterns.rounding_bottom(frame(u_shape(end_level=1.0)[:-1] + [103.0, 106.0, 104.0, 101.0, 102.0]))
    assert back["stage"] == "Retest"


def test_price_back_at_the_lows_is_not_a_pattern():
    closes = u_shape(end_level=0.5) + list(np.linspace(82, 66, 15))
    assert patterns.rounding_bottom(frame(closes)) is None


def test_failed_breakout():
    closes = u_shape(end_level=1.0)[:-1] + [104.0, 103.0, 99.0, 93.0]
    assert patterns.rounding_bottom(frame(closes))["stage"] == "Failed Breakout"


def test_v_shape_is_not_a_rounding_bottom():
    v = list(np.linspace(80, 100, 30)) + list(np.linspace(100, 60, 110)) + list(np.linspace(60, 95, 110))
    assert patterns.rounding_bottom(frame(v)) is None


def test_trends_and_shallow_dips_are_not_rounding_bottoms():
    assert patterns.rounding_bottom(frame(list(np.linspace(50, 150, 250)))) is None
    assert patterns.rounding_bottom(frame(list(np.linspace(150, 50, 250)))) is None
    assert patterns.rounding_bottom(frame(u_shape(bottom=93.0))) is None      # only 7% deep
    assert patterns.rounding_bottom(frame(u_shape(n=60))) is None             # base too short


# ---- scan ------------------------------------------------------------------

def test_eligible_keeps_only_ordinary_equity_isins():
    u = pd.DataFrame({"isin": ["INE002A01018", "INF204KB14I2", "INE002A20018", "IN9002A01024", "INE0CJD01037"]})
    assert scan.eligible(u)["isin"].tolist() == ["INE002A01018", "INE0CJD01037"]


def test_technical_score_missing_data_scores_zero():
    assert scan.technical_score({})[0] == 0
    assert scan.technical_score({"close": 100, "dma_50": None, "dma_200": None, "rsi_14": None})[0] == 0


def test_technical_score_components():
    strong = {"close": 100, "dma_50": 90, "dma_200": 80, "rsi_14": 60, "macd": 2, "macd_signal": 1,
              "high_52w": 101, "volume_ratio": 2.0, "chg_1d_pct": 1.0, "adx_14": 30}
    score, parts = scan.technical_score(strong)
    assert score == 75 and parts == {"trend": 30, "momentum": 15, "near_high": 15, "volume": 10, "trend_strength": 5}
    weak = {"close": 50, "dma_50": 90, "dma_200": 80, "rsi_14": 30, "macd": 1, "macd_signal": 2,
            "high_52w": 101, "volume_ratio": 0.5, "chg_1d_pct": -1.0, "adx_14": 10}
    assert scan.technical_score(weak)[0] == 10      # only 50 DMA above 200 DMA


def test_liquidity_and_short_history_statuses():
    assert scan.liquidity_status(10) == "Liquid" and scan.liquidity_status(2) == "Moderate"
    assert scan.liquidity_status(0.2) == "Illiquid" and scan.liquidity_status(None) == "Unknown"
    short = scan.scan_instrument(frame(list(np.linspace(100, 120, 50))))
    assert short["screening_status"] == "Insufficient history" and "dma_200" not in short
    full = scan.scan_instrument(frame(list(np.linspace(100, 200, 260))))
    assert full["screening_status"] == "Screened" and full["trend"] == "Uptrend"
    thin = scan.scan_instrument(frame(list(np.linspace(100, 200, 260)), [1.0] * 260))
    assert thin["screening_status"] == "Illiquid"


# ---- indices and sectors ---------------------------------------------------

def test_parse_index_close_handles_dashes():
    csv = (b"Index Name,Index Date,Open Index Value,High Index Value,Low Index Value,Closing Index Value,"
           b"Points Change,Change(%),Volume,Turnover (Rs. Cr.),P/E,P/B,Div Yield\n"
           b"Nifty 50,04-12-2026,25677.65,25802.65,25457.15,25698.9,50.4,.2,1,1,20.93,3.15,1.33\n"
           b"India VIX,04-12-2026,-,-,-,12.5,-,-,-,-,-,-,-\n")
    df = indices.parse_index_close(csv)
    assert df.loc[0, "date"] == "2026-12-04" and df.loc[0, "close"] == 25698.9 and df.loc[0, "pe"] == 20.93
    assert pd.isna(df.loc[1, "pe"]) and df.loc[1, "close"] == 12.5


def index_history(values_by_name):
    n = len(next(iter(values_by_name.values())))
    dates = pd.bdate_range("2025-10-01", periods=n).strftime("%Y-%m-%d")
    return pd.concat([pd.DataFrame({"date": dates, "index_name": name, "close": v, "pe": 20.0, "pb": 3.0})
                      for name, v in values_by_name.items()], ignore_index=True)


def test_sector_analysis_ranks_and_classifies():
    flat = np.full(260, 100.0)
    df = sectors.analyse(index_history({
        "Nifty 50": flat, "Nifty 500": flat,
        "Nifty India Defence": np.linspace(100, 200, 260),
        "Nifty IT": np.linspace(200, 100, 260),
    })).set_index("sector_name")
    assert df.loc["Defence", "classification"] == "Strong Momentum"
    assert df.loc["IT", "classification"] == "Downtrend"
    assert df.loc["Defence", "rs_n500_3m"] > 0 > df.loc["IT", "rs_n500_3m"]
    assert df.loc["Defence", "momentum_score_of_45"] > df.loc["IT", "momentum_score_of_45"]
    assert df.loc["Defence", "momentum_score_of_45"] <= 35          # no breadth supplied, so it scores zero
    assert df.loc["Power", "classification"] == "No index data" and pd.isna(df.loc["Power", "momentum_score_of_45"])


def test_breadth_counts():
    industry = pd.DataFrame({"isin": ["A", "B", "C", "D"], "industry": ["Power", "Power", "Power", "Realty"]})
    s = pd.DataFrame({"isin": ["A", "B", "C", "D"], "close": [10, 10, 10, 5.0], "dma_200": [8, 12, 9, 6.0],
                      "chg_1d_pct": [1, -1, 2, -3.0], "high_52w": [10, 20, 30, 40.0]})
    b = sectors.breadth(s, industry).set_index("industry")
    assert b.loc["Power", "breadth_pct"] == pytest.approx(66.67, abs=0.01)
    assert b.loc["Power", "advancing"] == 2 and b.loc["Power", "declining"] == 1
    assert b.loc["Power", "new_52w_highs"] == 1 and b.loc["Realty", "breadth_pct"] == 0
