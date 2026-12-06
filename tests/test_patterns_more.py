import numpy as np
import pandas as pd

from stockintel import patterns as pt


def frame(closes, volume=None, spread=0.005):
    c = pd.Series(closes, dtype=float)
    dates = pd.bdate_range("2025-01-01", periods=len(c)).strftime("%Y-%m-%d")
    return pd.DataFrame({"date": dates, "open": c, "high": c * (1 + spread), "low": c * (1 - spread), "close": c,
                         "prev_close": c.shift(1), "volume": volume if volume is not None else 1000.0})


def seg(a, b, n):
    return list(np.linspace(a, b, n, endpoint=False))


def test_pivots_find_swings():
    c = pd.Series(seg(10, 20, 10) + seg(20, 12, 10) + seg(12, 25, 10) + [25])
    highs, lows = pt.pivots(c)
    assert highs == [10] and lows == [20]


def test_double_bottom_and_breakout_status():
    base = seg(130, 100, 20) + seg(100, 116, 15) + seg(116, 101, 15) + seg(101, 112, 12)
    d = pt.double_bottom(frame(base))
    assert d and d["pattern"] == "Double Bottom" and d["status"] == "Forming"
    assert abs(d["level"] - 116) < 1 and abs(d["invalidation"] - 100) < 1.5
    out = pt.double_bottom(frame(base + seg(112, 122, 8)))
    assert out["status"] == "Breakout" and out["target"] > out["level"]


def test_double_bottom_rejects_uneven_lows_and_straight_declines():
    assert pt.double_bottom(frame(seg(130, 100, 20) + seg(100, 116, 15) + seg(116, 88, 15) + seg(88, 95, 12))) is None
    assert pt.double_bottom(frame(seg(200, 100, 80))) is None


def test_ascending_triangle():
    c = seg(90, 100, 8) + seg(100, 92, 6) + seg(92, 100, 8) + seg(100, 95, 6) + seg(95, 100, 8) + seg(100, 97, 6) \
        + seg(97, 100, 8) + seg(100, 98.5, 5) + seg(98.5, 99.5, 5)
    t = pt.ascending_triangle(frame(c))
    assert t and t["pattern"] == "Ascending Triangle" and t["status"] in ("Near Breakout", "Forming")
    assert pt.ascending_triangle(frame(seg(100, 60, 60))) is None


def test_symmetrical_triangle():
    n = 60
    amp = np.linspace(12, 1.5, n)
    c = 100 + amp * np.sin(np.arange(n) * 0.9)
    t = pt.symmetrical_triangle(frame(list(c), spread=0.002))
    assert t and t["pattern"] == "Symmetrical Triangle"
    assert pt.symmetrical_triangle(frame(list(100 + 10 * np.sin(np.arange(n) * 0.9)))) is None   # no convergence


def test_bull_flag():
    c = [100.0] * 20 + seg(100, 130, 10) + [130.0] + seg(129, 125, 8) + seg(125, 127, 6)
    f = pt.bull_flag(frame(c))
    assert f and f["pattern"] == "Bullish Flag" and f["pole_rise_pct"] >= 20
    deep = [100.0] * 20 + seg(100, 130, 10) + [130.0] + seg(129, 108, 8) + seg(108, 110, 6)
    assert pt.bull_flag(frame(deep)) is None                                # gave back too much of the pole


def test_flat_base_then_rectangle_breakout():
    c = seg(70, 100, 62) + [100 + 2 * np.sin(i) for i in range(41)]
    b = pt.flat_base(frame(c))
    assert b and b["pattern"] == "Flat Base"
    assert pt.flat_base(frame(c + [106.0]))["pattern"] == "Rectangle Breakout"
    assert pt.flat_base(frame([100.0] * 130)) is None                       # no prior advance


def test_higher_highs_and_lows():
    c = []
    for base in (100, 108, 116, 124):
        c += seg(base, base + 14, 12) + seg(base + 14, base + 8, 8)
    hh = pt.higher_highs_lows(frame(c + seg(132, 140, 8)))
    assert hh and hh["pattern"] == "Higher Highs and Higher Lows"
    assert pt.higher_highs_lows(frame(c[::-1])) is None


def test_inverse_head_and_shoulders():
    c = seg(130, 100, 15) + seg(100, 112, 12) + seg(112, 88, 15) + seg(88, 112, 15) + seg(112, 101, 12) + seg(101, 110, 10)
    h = pt.inverse_head_shoulders(frame(c))
    assert h and h["pattern"] == "Inverse Head and Shoulders" and abs(h["level"] - 112) < 1.5
    assert h["target"] > h["level"] > h["invalidation"]


def test_cup_and_handle():
    lead = list(np.linspace(80, 100, 30))
    x = np.linspace(-1, 0.97, 200)
    cup = list(65 + 35 * x ** 2)
    handle = seg(cup[-1], cup[-1] * 0.93, 10)
    ch = pt.cup_and_handle(frame(lead + cup + handle))
    assert ch and ch["pattern"] == "Cup and Handle" and ch["status"] in ("Forming", "Near Breakout")
    assert pt.cup_and_handle(frame(lead + cup)) is None or pt.cup_and_handle(frame(lead + cup))["pattern"] == "Cup and Handle"


def test_detect_all_is_quiet_on_noise_free_trends_and_never_raises():
    assert pt.detect_all(frame([100.0] * 300)) == []
    assert isinstance(pt.detect_all(frame(list(np.linspace(100, 50, 300)))), list)
    assert pt.detect_all(frame([100.0, 101.0])) == []
