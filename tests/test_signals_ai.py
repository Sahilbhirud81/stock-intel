import json

import numpy as np
import pandas as pd
import pytest

from stockintel import ai, signals


def frame(closes, volume=None):
    c = pd.Series(closes, dtype=float)
    dates = pd.bdate_range("2025-01-01", periods=len(c)).strftime("%Y-%m-%d")
    return pd.DataFrame({"date": dates, "close": c, "volume": volume if volume is not None else 1000.0})


def test_golden_cross_is_found_and_dated():
    c = list(np.linspace(150, 100, 230)) + list(np.linspace(100, 190, 40))      # long fall, then a strong rise
    s = signals.analyse(frame(c))
    assert s["ma_50_above_200"] and s["golden_cross_date"] is not None
    assert s["recent_golden_cross"] and "Golden cross" in s["ma_cross"] and s["ma_cross_days_ago"] <= signals.RECENT_DAYS
    assert not s["recent_death_cross"]


def test_death_cross_and_old_crosses_are_not_called_recent():
    c = list(np.linspace(100, 160, 230)) + list(np.linspace(160, 90, 40))
    s = signals.analyse(frame(c))
    assert not s["ma_50_above_200"] and s["recent_death_cross"] and "Death cross" in s["ma_cross"]
    old = signals.analyse(frame(c + [90.0] * 60))
    assert not old["recent_death_cross"] and old["ma_cross"].startswith("50 DMA below 200 DMA since")


def test_no_cross_and_short_history():
    s = signals.analyse(frame(list(np.linspace(100, 200, 300))))
    assert s["golden_cross_date"] is None and "no cross" in s["ma_cross"] and s["ma_50_above_200"]
    assert signals.analyse(frame([100.0] * 150)) == {}


def test_volume_surge_direction():
    c = [100.0 + 0.01 * (i % 2) for i in range(298)]
    vol = np.full(300, 1000.0)
    vol[-1] = 5000.0
    up = signals.analyse(frame(c + [100.0, 104.0], vol))
    assert up["volume_signal"].startswith("Buying surge") and up["volume_bias"] == "Buying"
    down = signals.analyse(frame(c + [100.0, 96.0], vol))
    assert down["volume_signal"].startswith("Selling surge") and down["volume_bias"] == "Selling"
    assert signals.analyse(frame(c + [100.0, 100.01]))["volume_bias"] == "Neutral"


# ---- AI review answer checking -------------------------------------------------------

GOOD = {"action": "hold", "confidence": "medium", "summary": "S", "thesis": "T", "reasons_for": ["a"],
        "reasons_against": ["b"], "what_would_change_this_view": ["c"], "sector_view": "v", "data_gaps": [],
        "latest_results": {"period": "Q2 FY27", "headline": "h", "source_url": "https://example.com/r"},
        "concall": {"quarter": "Q2 FY27", "highlights": ["x"], "source_url": ""},
        "news": [{"date": "2026-11-01", "headline": "Order win", "impact": "Positive", "source_url": "https://example.com/n"},
                 {"date": "2026-11-02", "headline": "Rumour", "impact": "Negative", "source_url": "trust me"}]}


def test_unsourced_items_are_dropped_and_reported():
    out = ai.validate("Here is the review:\n" + json.dumps(GOOD))
    assert out["action"] == "HOLD" and out["confidence"] == "Medium"
    assert out["latest_results"]["source_url"] == "https://example.com/r"
    assert out["concall"] is None                                   # no link, so not kept
    assert [n["headline"] for n in out["news"]] == ["Order win"]
    assert "unsourced" in out["data_gaps"][-1] and "concall" in out["data_gaps"][-1]


def test_invalid_answers_are_rejected():
    for bad in ("no json here", json.dumps({**GOOD, "action": "GUARANTEED MULTIBAGGER"}), json.dumps([1, 2])):
        with pytest.raises(ValueError):
            ai.validate(bad)
    assert ai.validate(json.dumps({**GOOD, "confidence": "certain"}))["confidence"] == "Low"


def test_failed_review_is_not_saved_and_private_position_details_are_not_sent(tmp_path, monkeypatch):
    seen = {}

    def fake(prompt, timeout=900):
        seen["prompt"] = prompt
        return json.dumps(GOOD), "ok"
    monkeypatch.setattr(ai, "run_claude_web", fake)
    row = {"supplied_symbol": "AAA", "company_name": "Aaa Limited", "stock_id": "S1", "quantity": 4321,
           "average_cost": 987.65, "invested": 4267635.65, "weight_pct": 5.0, "close": 100.0, "price_date": "2026-12-04"}
    res = ai.review_one(row)
    assert res["status"] == "ok" and res["symbol"] == "AAA"
    assert "4321" not in seen["prompt"] and "987.65" not in seen["prompt"] and "4267635" not in seen["prompt"]
    ai.save(res, tmp_path)
    assert ai.load_all(tmp_path)["AAA"]["action"] == "HOLD"
    monkeypatch.setattr(ai, "run_claude_web", lambda p, timeout=900: (None, "timeout"))
    assert ai.review_one(row)["status"].startswith("Failed")
    assert len(ai.news_table(ai.load_all(tmp_path))) == 1


# ---- final view and whole-portfolio review ----------------------------------------------

def test_final_view_keeps_sourced_parts_and_drops_unsourced_facts():
    fv = {"conclusion": "Hold.", "order_book": "Rs 4,708 crore", "order_book_as_of": "2026-09-30",
          "order_book_source_url": "https://example.com/ob", "future_growth": "Management guides 30% growth",
          "future_growth_source_url": ""}
    out = ai.validate(json.dumps({**GOOD, "final_view": fv}))
    f = out["final_view"]
    assert f["conclusion"] == "Hold." and f["order_book"] == "Rs 4,708 crore"
    assert f["order_book_source_url"] == "https://example.com/ob"
    assert f["future_growth"] == "Not found" and f["future_growth_source_url"] is None   # a claim with no link is dropped
    assert "final future growth" in out["data_gaps"][-1]
    na = ai.validate(json.dumps({**GOOD, "final_view": {"conclusion": "c", "order_book": "Not applicable: a bank",
                                                        "future_growth": "Not found"}}))["final_view"]
    assert na["order_book"] == "Not applicable: a bank" and na["order_book_source_url"] is None
    assert ai.validate(json.dumps(GOOD))["final_view"] is None


FACTS = [{"symbol": "AAA", "analyst_action": "HOLD"}, {"symbol": "BBB", "analyst_action": "BUY MORE"},
         {"symbol": "CCC", "analyst_action": None}]


def test_portfolio_review_keeps_only_real_holdings_and_allowed_actions():
    answer = json.dumps({"overall": "Fine.", "strengths": ["s"], "risks": ["r"], "concentration": "c",
                         "holdings": [{"symbol": "AAA", "final_action": "book partial profit", "conviction_rank": 2, "reason": "big"},
                                      {"symbol": "ZZZ", "final_action": "EXIT", "conviction_rank": 1, "reason": "invented"},
                                      {"symbol": "BBB", "final_action": "SURE MULTIBAGGER", "conviction_rank": 1, "reason": "x"}],
                         "add_first": ["BBB", "ZZZ"], "trim_first": ["AAA"], "watch_next": ["w"]})
    out = ai.validate_portfolio(answer, FACTS)
    rows = {h["symbol"]: h for h in out["holdings"]}
    assert set(rows) == {"AAA", "BBB", "CCC"}                               # invented symbol dropped
    assert rows["AAA"]["final_action"] == "BOOK PARTIAL PROFIT" and rows["AAA"]["from"] == "Portfolio review"
    assert rows["BBB"]["final_action"] == "BUY MORE" and rows["BBB"]["from"] == "Stock review"   # bad action: own view kept
    assert rows["CCC"]["final_action"] == "WAIT"                           # never reviewed: no action invented
    assert out["add_first"] == ["BBB"] and out["trim_first"] == ["AAA"]
    with pytest.raises(ValueError):
        ai.validate_portfolio(json.dumps({"holdings": []}), FACTS)


def test_grouping_and_final_actions():
    reviews = {"AAA": {"action": "HOLD"}, "BBB": {"action": "BUY MORE"}}
    port = {"holdings": [{"symbol": "AAA", "final_action": "REDUCE"}]}
    acts = ai.final_actions(reviews, port)
    assert acts == {"AAA": "REDUCE", "BBB": "BUY MORE"}
    groups = dict(ai.grouped(acts))
    assert groups["Buy more"] == ["BBB"] and groups["Reduce"] == ["AAA"] and groups["Exit"] == []
    assert ai.final_actions(reviews, {}) == {"AAA": "HOLD", "BBB": "BUY MORE"}


def test_portfolio_facts_leave_out_quantity_and_cost():
    import pandas as pd
    hold = pd.DataFrame([{"supplied_symbol": "AAA", "company_name": "A Ltd", "sector": "Banks", "weight_pct": 4.0,
                          "unrealized_return_pct": 10.0, "trend": "Uptrend", "recommended_action": "ADD",
                          "quantity": 123, "average_cost": 45.6, "invested_value": 5608.8}])
    facts = ai.portfolio_facts(hold, {"AAA": {"action": "HOLD", "confidence": "Medium", "summary": "S",
                                              "final_view": {"conclusion": "C", "order_book": "O", "future_growth": "G"}}})
    assert facts[0]["conclusion"] == "C" and facts[0]["analyst_action"] == "HOLD"
    assert not {"quantity", "average_cost", "invested_value"} & set(facts[0])
    assert "123" not in json.dumps(facts) and "45.6" not in json.dumps(facts)
