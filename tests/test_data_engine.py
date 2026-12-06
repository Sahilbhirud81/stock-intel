import datetime as dt

import numpy as np
import pandas as pd
import pytest

from stockintel import prices, sources, technicals, universe


def bars(closes, start="2026-01-01"):
    dates = pd.bdate_range(start, periods=len(closes)).strftime("%Y-%m-%d")
    c = pd.Series(closes, dtype=float)
    # prev_close is the raw previous close, exactly as the exchange files publish it
    return pd.DataFrame({"date": dates, "open": c, "high": c + 1, "low": c - 1, "close": c,
                         "prev_close": c.shift(1), "volume": 1000.0})


def raw_bhav(rows):
    cols = ["TradDt", "FinInstrmTp", "FinInstrmId", "ISIN", "TckrSymb", "SctySrs", "FinInstrmNm", "OpnPric",
            "HghPric", "LwPric", "ClsPric", "PrvsClsgPric", "TtlTradgVol", "TtlTrfVal", "TtlNbOfTxsExctd"]
    return pd.DataFrame(rows, columns=cols, dtype=str)


# ---- sources -------------------------------------------------------------

def test_normalise_bhavcopy_keeps_only_stocks_and_types_numbers():
    raw = raw_bhav([
        ["2026-12-04", "STK", "500002", "INE117A01022", "ABB ", "A", "ABB INDIA LIMITED", "10", "12", "9", "11", "10.5", "100", "1100", "7"],
        ["2026-12-04", "IDX", "1", "", "NIFTY", "", "INDEX", "1", "1", "1", "1", "1", "0", "0", "0"],
    ])
    out = sources.normalise_bhavcopy(raw, "BSE")
    assert len(out) == 1
    assert out.loc[0, "symbol"] == "ABB" and out.loc[0, "close"] == 11.0 and out.loc[0, "exchange"] == "BSE"
    assert list(out.columns) == sources.PRICE_COLUMNS


# ---- price store ---------------------------------------------------------

def sample_day(exchange):
    return pd.DataFrame([{"date": "2026-12-04", "exchange": exchange, "isin": "INE000000001", "symbol": "X",
                          "code": "1", "series": "EQ", "name": "X LTD", "open": 1.0, "high": 1.0, "low": 1.0,
                          "close": 1.0, "prev_close": 1.0, "volume": 1.0, "turnover": 1.0, "trades": 1.0}])


def test_update_saves_day_once_and_never_rewrites(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(sources, "nse_bhavcopy", lambda d: calls.append(d) or sample_day("NSE"))
    monkeypatch.setattr(sources, "bse_bhavcopy", lambda d: sample_day("BSE"))
    friday = dt.date(2026, 12, 4)
    first = prices.update(days_back=0, today=friday, pause=0, base=tmp_path)
    second = prices.update(days_back=0, today=friday, pause=0, base=tmp_path)
    assert first["saved"] == ["2026-12-04"] and second["saved"] == [] and second["already_present"] == 1
    assert len(calls) == 1
    assert len(pd.read_parquet(prices.path_for(friday, tmp_path))) == 2


def test_update_does_not_save_partial_days(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "nse_bhavcopy", lambda d: sample_day("NSE"))
    monkeypatch.setattr(sources, "bse_bhavcopy", lambda d: None)
    s = prices.update(days_back=0, today=dt.date(2026, 12, 4), pause=0, base=tmp_path)
    assert s["saved"] == [] and len(s["errors"]) == 1
    assert prices.available_dates(tmp_path) == []


def test_update_checks_weekends_for_special_sessions(tmp_path, monkeypatch):
    sunday = dt.date(2026, 2, 1)           # Budget-day special session
    monkeypatch.setattr(sources, "nse_bhavcopy", lambda d: sample_day("NSE") if d == sunday else None)
    monkeypatch.setattr(sources, "bse_bhavcopy", lambda d: sample_day("BSE") if d == sunday else None)
    s = prices.update(days_back=1, today=sunday, pause=0, base=tmp_path)
    assert s["saved"] == ["2026-02-01"] and s["no_data"] == ["2026-01-31"] and s["errors"] == []


def test_bse_web_page_on_holiday_is_treated_as_no_file(monkeypatch):
    monkeypatch.setattr(sources, "_get", lambda url: b"<!DOCTYPE html><html>\n<head>\n,,,,,,\n</html>")
    assert sources.bse_bhavcopy(dt.date(2026, 10, 2)) is None
    assert sources.nse_bhavcopy(dt.date(2026, 10, 2)) is None


def test_normal_series_preferred_over_block_deal_series():
    eq = sample_day("NSE").assign(series="EQ", volume=10.0, close=100.0)
    bl = sample_day("NSE").assign(series="BL", volume=9999.0, close=95.0)
    h = prices.history_for(pd.concat([bl, eq]), "INE000000001", "X")
    assert len(h) == 1 and h["close"].iloc[0] == 100.0


def test_bse_history_used_before_nse_listing_without_false_adjustment():
    bse = sample_day("BSE").assign(date="2026-04-17", close=100.0)
    bse_dup = sample_day("BSE").assign(date="2026-04-20", close=101.0)
    nse = sample_day("NSE").assign(date="2026-04-20", close=101.5, prev_close=100.6)
    h = prices.history_for(pd.concat([bse, bse_dup, nse]), "INE000000001", "X")
    assert h["exchange"].tolist() == ["BSE", "NSE"]
    assert not prices.adjust_for_corporate_actions(h)["adj_event"].any()


def test_primary_series_prefers_nse():
    df = pd.concat([sample_day("NSE"), sample_day("BSE"),
                    sample_day("BSE").assign(isin="INE000000002")], ignore_index=True)
    out = prices.primary_series(df).set_index("isin")["exchange"].to_dict()
    assert out == {"INE000000001": "NSE", "INE000000002": "BSE"}


def test_history_follows_nse_symbol_across_isin_change():
    old = sample_day("NSE").assign(date="2026-12-03", isin="INE000000001")
    new = sample_day("NSE").assign(date="2026-12-04", isin="INE000000099")   # new ISIN after a split
    other = sample_day("NSE").assign(symbol="Y", isin="INE000000005")
    h = prices.history_for(pd.concat([old, new, other]), "INE000000099", "X")
    assert h["date"].tolist() == ["2026-12-03", "2026-12-04"]
    bse_only = sample_day("BSE").assign(isin="INE000000007")
    assert len(prices.history_for(bse_only, "INE000000007", float("nan"))) == 1


def test_split_is_back_adjusted():
    df = bars([100, 102, 51, 52])          # price halves overnight: 1:1 bonus or 2-for-1 split
    adj = prices.adjust_for_corporate_actions(df)
    assert adj["close"].tolist() == pytest.approx([50, 51, 51, 52])
    assert adj["prev_close"].tolist()[1:] == pytest.approx([50, 51, 51])
    assert adj["volume"].tolist() == pytest.approx([2000, 2000, 1000, 1000])
    assert int(adj["adj_event"].sum()) == 1 and adj["adj_ratio"].iloc[2] == 0.5


def test_split_with_isin_change_and_ex_day_price_move():
    # Real shape seen in exchange data: close 3143.3, next day new ISIN, open 641 (1-for-5 split)
    df = bars([3329.9, 3143.3, 652.8, 671.4]).assign(isin=["A", "A", "B", "B"])
    df.loc[2, "open"] = 641.0
    adj = prices.adjust_for_corporate_actions(df)
    assert adj["adj_ratio"].iloc[2] == pytest.approx(0.2)
    assert adj["close"].tolist() == pytest.approx([665.98, 628.66, 652.8, 671.4])


def test_two_actions_compound():
    df = bars([400, 200, 100])
    adj = prices.adjust_for_corporate_actions(df)
    assert adj["close"].tolist() == pytest.approx([100, 100, 100])


def test_no_adjustment_for_ordinary_moves():
    df = bars([100, 80, 96, 75])           # up to about 22% a day, no ISIN change
    adj = prices.adjust_for_corporate_actions(df)
    assert adj["close"].tolist() == [100, 80, 96, 75] and not adj["adj_event"].any()


def test_detect_action_ratio_rules():
    assert prices.detect_action_ratio(0.493, True) == 0.5
    assert prices.detect_action_ratio(0.204, True) == pytest.approx(0.2)
    assert prices.detect_action_ratio(0.80, True) == pytest.approx(0.8)    # 1:4 bonus needs the ISIN signal
    assert prices.detect_action_ratio(0.80, False) is None                 # could be an ordinary fall
    assert prices.detect_action_ratio(0.98, True) is None                  # ISIN change without price change
    assert prices.detect_action_ratio(0.66, False) == pytest.approx(2 / 3)
    assert prices.detect_action_ratio(float("nan"), True) is None


# ---- technicals ----------------------------------------------------------

def test_sma_needs_full_window():
    s = technicals.sma(pd.Series([1, 2, 3, 4, 5], dtype=float), 3)
    assert np.isnan(s.iloc[1]) and s.iloc[2] == 2 and s.iloc[4] == 4


def test_rsi_extremes_and_range():
    up = technicals.rsi(pd.Series(range(1, 40), dtype=float))
    down = technicals.rsi(pd.Series(range(40, 1, -1), dtype=float))
    assert up.iloc[-1] == 100 and down.iloc[-1] == pytest.approx(0)
    mixed = technicals.rsi(pd.Series(np.sin(np.arange(80) / 3) * 10 + 100))
    assert mixed.dropna().between(0, 100).all()


def test_atr_of_constant_range():
    df = bars([100] * 40)                  # high-low is always 2
    assert technicals.atr(df).iloc[-1] == pytest.approx(2)


def test_snapshot_returns_none_when_history_is_short():
    snap = technicals.snapshot(bars(list(range(100, 130))))
    assert snap["dma_20"] is not None and snap["dma_200"] is None and snap["high_52w"] is None
    assert technicals.trend_label(snap) == "Insufficient history"


def test_trend_labels():
    rising = technicals.snapshot(bars(list(np.linspace(100, 400, 260))))
    falling = technicals.snapshot(bars(list(np.linspace(400, 100, 260))))
    assert technicals.trend_label(rising) == "Uptrend" and technicals.trend_label(falling) == "Downtrend"
    assert rising["chg_1d_pct"] > 0 and rising["high_52w"] == pytest.approx(401)


# ---- universe ------------------------------------------------------------

def lists():
    eq = pd.DataFrame({"SYMBOL": ["AAA", "BBB"], "NAME_OF_COMPANY": ["Aaa Limited", "Bbb Limited"],
                       "SERIES": ["EQ", "EQ"], "DATE_OF_LISTING": ["01-JAN-2020"] * 2,
                       "ISIN_NUMBER": ["INE000000001", "INE000000002"]})
    sme = pd.DataFrame({"SYMBOL": ["SSS"], "NAME_OF_COMPANY": ["Sss Limited"], "SERIES": ["SM"],
                        "DATE_OF_LISTING": ["01-Jan-25"], "ISIN_NUMBER": ["INE000000003"]})
    bse = pd.DataFrame({"isin": ["INE000000001", "INE000000009"], "code": ["500001", "500009"],
                        "symbol": ["AAA", "ZZZ"], "name": ["AAA LTD", "ZZZ LTD"], "series": ["A", "X"]})
    return eq, sme, bse


def test_universe_one_row_per_isin_with_exchange_flags():
    u = universe.build(*lists(), as_of="2026-12-04").set_index("isin")
    assert len(u) == 4 and u.index.is_unique
    assert u.loc["INE000000001", "exchange"] == "BOTH" and u.loc["INE000000001", "bse_code"] == "500001"
    assert u.loc["INE000000002", "exchange"] == "NSE"
    assert u.loc["INE000000009", "exchange"] == "BSE" and u.loc["INE000000009", "company_name"] == "ZZZ LTD"
    assert bool(u.loc["INE000000003", "sme_flag"]) and not bool(u.loc["INE000000001", "sme_flag"])


def test_resolve_exact_only():
    u = universe.build(*lists())
    r = universe.resolve(["AAA", "ZZZ", "AA", "aaa"], u).set_index("supplied_symbol")
    assert r.loc["AAA", "method"] == "Exact NSE symbol" and r.loc["AAA", "isin"] == "INE000000001"
    assert r.loc["ZZZ", "method"] == "Exact BSE symbol"
    assert r.loc["AA", "status"] == "UNRESOLVED" and r.loc["aaa", "status"] == "UNRESOLVED"
