import numpy as np
import pandas as pd
import pytest

from stockintel import backtest as bt
from stockintel import notify, research


def frame(closes, volume=1000.0, turnover=5e7):
    c = pd.Series(closes, dtype=float)
    dates = pd.bdate_range("2024-01-01", periods=len(c)).strftime("%Y-%m-%d")
    return pd.DataFrame({"date": dates, "isin": "INE000A01010", "open": c.shift(1).fillna(c.iloc[0]), "high": c * 1.01,
                         "low": c * 0.99, "close": c, "volume": volume, "turnover": turnover})


def bench_for(df, drift=0.0):
    return pd.Series(100 * (1 + drift) ** np.arange(len(df)), index=df["date"])


def breakout_series(after=100):
    return [100.0] * 250 + [112.0] + [113.0] * after


# ---- backtest ------------------------------------------------------------------------

def test_breakout_signal_enters_next_day_open_and_never_looks_ahead():
    df = frame(breakout_series())
    vol = np.full(len(df), 1000.0)
    vol[250] = 5000.0
    df["volume"] = vol
    trades = bt.trades_for(df, bench_for(df), "AAA")
    brk = [t for t in trades if t["strategy_id"] == "BRK"]
    assert {t["horizon"] for t in brk} == {"1M", "3M"}                 # 6M and 1Y not reached: not counted
    one = brk[0]
    assert one["signal_date"] == df["date"][250] and one["entry_date"] == df["date"][251]
    assert one["entry_price"] == df["open"][251] == 112.0             # next day's open, not the signal close
    assert one["net_return_pct"] == pytest.approx((113 / 112 - 1) * 100 - bt.ROUND_TRIP_COST_PCT)
    # Truncating the future must not change the signal: same signal day with fewer later rows.
    early = bt.signals(df.iloc[:252].reset_index(drop=True))
    assert bool(early["BRK"].iloc[250]) and not early["BRK"].iloc[:250].any()


def test_no_signal_without_volume_or_liquidity():
    quiet = frame(breakout_series())                                    # breakout on ordinary volume
    assert not bt.signals(quiet)["BRK"].any()
    thin = frame(breakout_series(), turnover=1e5)
    vol = np.full(len(thin), 1000.0)
    vol[250] = 5000.0
    thin["volume"] = vol
    assert not bt.signals(thin)["BRK"].any()


def test_stock_that_stops_trading_is_kept_and_marked():
    df = frame(breakout_series(after=10))
    vol = np.full(len(df), 1000.0)
    vol[250] = 5000.0
    df["volume"] = vol
    longer = pd.bdate_range("2024-01-01", periods=len(df) + 200).strftime("%Y-%m-%d")
    bench = pd.Series(100.0, index=longer)                              # market carried on after the stock stopped
    brk = [t for t in bt.trades_for(df, bench, "GONE") if t["strategy_id"] == "BRK"]
    assert brk and all(t["status"] == "Exit data missing" for t in brk)
    assert all(t["exit_date"] == df["date"].iloc[-1] for t in brk)


def test_short_history_gives_no_trades_and_summary_adds_up():
    assert bt.trades_for(frame([100.0] * 100), pd.Series(dtype=float), "X") == []
    t = pd.DataFrame({"strategy_id": ["BRK"] * 4, "horizon": ["1M"] * 4, "signal_date": ["2025-01-01"] * 4,
                      "net_return_pct": [10.0, -5.0, 20.0, -5.0], "benchmark_return_pct": [1.0] * 4,
                      "excess_return_pct": [9.0, -6.0, 19.0, -6.0], "max_drawdown_pct": [-2.0] * 4,
                      "status": ["Closed"] * 3 + ["Exit data missing"]})
    s = bt.summarise(t).iloc[0]
    assert s["trades"] == 4 and s["win_rate_pct"] == 50 and s["avg_net_return_pct"] == 5
    assert s["gain_to_loss"] == 3 and s["exit_data_missing"] == 1 and s["share_beating_benchmark_pct"] == 50


def test_uncommon_ratio_with_new_isin_is_adjusted_and_unexplained_jumps_are_flagged():
    from stockintel import prices
    assert prices.detect_action_ratio(0.073, True) == pytest.approx(0.073)      # split plus bonus on one day
    assert prices.detect_action_ratio(0.073, False) is None
    assert prices.detect_action_ratio(0.5, True) == 0.5                          # common ratios unchanged
    c = [100.0] * 5 + [7.3] * 5
    df = pd.DataFrame({"date": pd.bdate_range("2026-01-01", periods=10).strftime("%Y-%m-%d"), "isin": "INE000A01010",
                       "open": c, "high": c, "low": c, "close": c, "prev_close": [100.0] + c[:-1], "volume": 10.0})
    out = prices.adjust_for_corporate_actions(df)
    assert out["adj_suspect"].sum() == 1 and not out["adj_event"].any()         # same ISIN: flagged, not adjusted
    df.loc[5:, "isin"] = "INE000A01028"
    out = prices.adjust_for_corporate_actions(df)
    assert out["adj_event"].sum() == 1 and not out["adj_suspect"].any()
    assert out["close"].iloc[0] == pytest.approx(7.3)


def test_trades_across_an_unexplained_jump_are_excluded():
    df = frame(breakout_series())
    vol = np.full(len(df), 1000.0)
    vol[250] = 5000.0
    df["volume"] = vol
    df["adj_suspect"] = False
    df.loc[260, "adj_suspect"] = True
    brk = [t for t in bt.trades_for(df, bench_for(df), "AAA") if t["strategy_id"] == "BRK"]
    assert brk and all(t["status"].startswith("Excluded") for t in brk)


# ---- notifications ------------------------------------------------------------------

KEYS = ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "NOTIFY_EMAIL_TO"]


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(notify, "ENV_FILE", tmp_path / ".env")
    return tmp_path / ".env"


def test_nothing_is_sent_when_not_configured(clean_env, monkeypatch):
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: pytest.fail("must not send"))
    assert notify.channels() == [] and notify.send("s", "t") == {}


def test_env_file_is_read_and_real_environment_wins(clean_env, monkeypatch):
    clean_env.write_text("# comment\nTELEGRAM_BOT_TOKEN='abc'\nTELEGRAM_CHAT_ID=42\n", encoding="utf-8")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "99")
    notify.load_env(clean_env)
    import os
    assert os.environ["TELEGRAM_BOT_TOKEN"] == "abc" and os.environ["TELEGRAM_CHAT_ID"] == "99"
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")


def test_telegram_failure_is_reported_without_leaking_the_token(clean_env, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET-TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    sent = {}

    class Reply:
        status_code = 401

    def post(url, data, timeout):
        sent.update(url=url, data=data)
        return Reply()
    monkeypatch.setattr(notify.requests, "post", post)
    out = notify.send("Subject", "x" * 9000)
    assert out["telegram"].startswith("failed") and "SECRET-TOKEN" not in out["telegram"]
    assert len(sent["data"]["text"]) <= notify.TELEGRAM_LIMIT


# ---- order-book / concall tables ----------------------------------------------------

def test_parse_rows_keeps_known_keys_and_never_turns_text_into_numbers():
    answer = 'Here you go:\n```json\n[{"current_order_book": 12500, "previous_order_book": "about 10,000", ' \
             '"unit": "Rs crore", "made_up_key": 1, "order_award_status": " Confirmed "}, {}, "junk"]\n```'
    rows = research.parse_rows(answer, "orderbook")
    assert len(rows) == 1 and rows[0]["current_order_book"] == 12500
    assert rows[0]["previous_order_book"] is None and "made_up_key" not in rows[0]
    assert rows[0]["order_award_status"] == "Confirmed"
    with pytest.raises(ValueError):
        research.parse_rows("I could not find anything.", "orderbook")


def test_numbers_not_in_the_document_are_removed():
    rows = [{"current_order_book": 12500, "annual_revenue": 4321.5, "new_orders_received": 777}]
    out = research.numbers_in_document(rows, "Order book stood at Rs 12,500 crore. Revenue was 4321.5 crore.")[0]
    assert out["current_order_book"] == 12500 and out["annual_revenue"] == 4321.5
    assert out["new_orders_received"] is None and "new_orders_received" in out["check"]


def test_store_rows_replaces_the_same_document_and_keeps_others(tmp_path):
    research.store_rows("AAA", "q1.pdf", "concall", [{"discussion_topic": "Margins"}, {"discussion_topic": "Capex"}], tmp_path)
    research.store_rows("BBB", "q1.pdf", "concall", [{"discussion_topic": "Orders"}], tmp_path)
    research.store_rows("AAA", "q1.pdf", "concall", [{"discussion_topic": "Margins v2"}], tmp_path)
    t = research.load_table("concall", tmp_path)
    assert sorted(t["discussion_topic"]) == ["Margins v2", "Orders"]
    assert research.store_rows("AAA", "x.pdf", "concall", [], tmp_path) == 0
