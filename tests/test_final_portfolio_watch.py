"""Final view, whole-portfolio review, ask-about-a-company and the Keep on Eye list."""
import json

import pandas as pd
import pytest

from stockintel import ai, watch

GOOD = {"action": "hold", "confidence": "medium", "summary": "S", "thesis": "T", "reasons_for": ["a"],
        "reasons_against": ["b"], "what_would_change_this_view": ["c"], "sector_view": "v", "data_gaps": [],
        "latest_results": None, "concall": None, "news": []}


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


def test_valuation_needs_a_source_and_multibagger_case_is_never_a_promise():
    out = ai.validate(json.dumps({**GOOD, "valuation": {"view": "cheap", "detail": "P/E 12 vs 20", "source_url": ""},
                                  "multibagger_case": {"potential": "Guaranteed 10x", "why": "w",
                                                       "what_must_go_right": ["x"], "what_could_break_it": ["y"]}}))
    assert out["valuation"] is None and "valuation" in out["data_gaps"][-1]
    assert out["multibagger_case"]["potential"] == "Not enough evidence"       # only the four allowed labels
    ok = ai.validate(json.dumps({**GOOD, "valuation": {"view": "expensive", "detail": "d", "source_url": "https://e.com/v"},
                                 "multibagger_case": {"potential": "medium", "why": "w"}}))
    assert ok["valuation"]["view"] == "Expensive" and ok["multibagger_case"]["potential"] == "Medium"


def test_actions_depend_on_whether_the_stock_is_owned():
    buy = json.dumps({**GOOD, "action": "keep on eye"})
    assert ai.validate(buy, ai.CANDIDATE_ACTIONS)["action"] == "KEEP ON EYE"
    with pytest.raises(ValueError):
        ai.validate(buy)                                    # not an action for a stock you own
    with pytest.raises(ValueError):
        ai.validate(json.dumps(GOOD), ai.CANDIDATE_ACTIONS)  # HOLD makes no sense for a stock you do not own


def test_research_sends_question_as_data_and_uses_candidate_actions(monkeypatch):
    seen = {}

    def fake(prompt, timeout=900, tools="WebSearch,WebFetch"):
        seen["prompt"] = prompt
        return json.dumps({**GOOD, "action": "AVOID"}), "ok"

    monkeypatch.setattr(ai, "run_claude_web", fake)
    r = ai.research({"company_name": "X Ltd"}, {"symbol": "X"}, owned=False, question="Is debt   rising?")
    assert r["status"] == "ok" and r["action"] == "AVOID" and r["owned"] is False and r["question"] == "Is debt rising?"
    assert "<question>Is debt rising?</question>" in seen["prompt"] and "does not own" in seen["prompt"]
    assert "KEEP ON EYE" in seen["prompt"] and "BOOK PARTIAL PROFIT" not in seen["prompt"].split("action must be one of")[1][:80]
    monkeypatch.setattr(ai, "run_claude_web", lambda *a, **k: ("I think it is great", "ok"))
    assert ai.research({}, {"symbol": "X"}, owned=False)["status"].startswith("Failed")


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
    acts = ai.final_actions(reviews, {"holdings": [{"symbol": "AAA", "final_action": "REDUCE"}]})
    assert acts == {"AAA": "REDUCE", "BBB": "BUY MORE"}
    groups = dict(ai.grouped(acts))
    assert groups["Buy more"] == ["BBB"] and groups["Reduce"] == ["AAA"] and groups["Exit"] == []
    assert ai.final_actions(reviews, {}) == {"AAA": "HOLD", "BBB": "BUY MORE"}


def test_portfolio_facts_leave_out_quantity_and_cost():
    hold = pd.DataFrame([{"supplied_symbol": "AAA", "company_name": "A Ltd", "sector": "Banks", "weight_pct": 4.0,
                          "unrealized_return_pct": 10.0, "trend": "Uptrend", "recommended_action": "ADD",
                          "quantity": 123, "average_cost": 45.6, "invested_value": 5608.8}])
    facts = ai.portfolio_facts(hold, {"AAA": {"action": "HOLD", "confidence": "Medium", "summary": "S",
                                              "final_view": {"conclusion": "C", "order_book": "O", "future_growth": "G"}}})
    assert facts[0]["conclusion"] == "C" and facts[0]["analyst_action"] == "HOLD"
    assert not {"quantity", "average_cost", "invested_value"} & set(facts[0])
    assert "123" not in json.dumps(facts) and "45.6" not in json.dumps(facts)


# ---- ask and Keep on Eye ----------------------------------------------------------------

def scan_frame(rows):
    base = {"screening_status": "Screened", "liquidity_status": "Liquid", "trend": "Uptrend", "close": 105.0,
            "dma_50": 100.0, "rsi_14": 60.0, "technical_score": 70.0, "median_turnover_cr": 5.0, "industry": None,
            "bse_code": None, "recent_golden_cross": False, "approaching_golden_cross": False, "pattern": None,
            "pattern_status": None, "rb_stage": None, "volume_bias": "Neutral", "breakout_status": "None"}
    return pd.DataFrame([{**base, "isin": f"IN{i}", "nse_symbol": r["company_name"].split()[0].upper(), **r}
                         for i, r in enumerate(rows)])


def test_find_company_by_symbol_code_or_name():
    s = scan_frame([{"company_name": "Tata Power Company Limited", "nse_symbol": "TATAPOWER", "median_turnover_cr": 90},
                    {"company_name": "Tata Steel Limited", "nse_symbol": "TATASTEEL", "median_turnover_cr": 200},
                    {"company_name": "Small Power Ltd", "nse_symbol": None, "bse_code": 512345}])
    assert list(watch.find_company("tatapower", s)["nse_symbol"]) == ["TATAPOWER"]
    assert list(watch.find_company("tata", s)["nse_symbol"]) == ["TATASTEEL", "TATAPOWER"]      # most traded first
    assert list(watch.find_company("power limited", s)["company_name"]) == ["Tata Power Company Limited", "Small Power Ltd"]
    assert list(watch.find_company("512345", s)["company_name"]) == ["Small Power Ltd"]
    assert watch.key_of(s.iloc[2].to_dict()) == "BSE512345"
    assert len(watch.find_company("no such company", s)) == 0 and len(watch.find_company("  ", s)) == 0


def test_shortlist_needs_a_signal_and_rejects_stretched_illiquid_or_owned_stocks():
    signal = {"recent_golden_cross": True, "volume_bias": "Buying"}
    s = scan_frame([
        {"company_name": "Good One", **signal},
        {"company_name": "Nosignal Two"},
        {"company_name": "Stretched Three", **signal, "close": 120.0},
        {"company_name": "Hot Four", **signal, "rsi_14": 82.0},
        {"company_name": "Illiquid Five", **signal, "liquidity_status": "Illiquid", "screening_status": "Illiquid"},
        {"company_name": "Down Six", **signal, "trend": "Downtrend"},
        {"company_name": "Owned Seven", **signal},
        {"company_name": "Unchecked Eight", **signal, "screening_status": "Price data needs checking"},
        {"company_name": "Pattern Nine", "pattern": "Flat Base", "pattern_status": "Near Breakout", "technical_score": 90.0},
    ])
    owned = {s.loc[s["company_name"] == "Owned Seven", "isin"].iloc[0]}
    out = watch.shortlist(s, owned, 10)
    assert list(out["company_name"]) == ["Good One", "Pattern Nine"]
    assert "golden cross" in out.iloc[0]["timing_reasons"] and out.iloc[0]["timing_points"] == 4


def test_shortlist_limits_each_industry():
    signal = {"recent_golden_cross": True, "industry": "Banks"}
    s = scan_frame([{"company_name": f"Bank{i} Ltd", **signal, "technical_score": 90 - i} for i in range(5)])
    assert len(watch.shortlist(s, set(), 10)) == watch.PER_INDUSTRY


def test_keep_on_eye_table_puts_best_first_and_avoid_last():
    eye = {"entries": [{"symbol": s, "company_name": s, "timing_points": 4, "timing_reasons": "t", "technical_score": 70,
                        "close": 100} for s in ("A", "B", "C", "D")]}
    def ans(action, potential, view):
        return {"action": action, "confidence": "Medium", "summary": "s", "reviewed_on": "2026-12-06",
                "valuation": {"view": view, "detail": "d", "source_url": "https://e.com"},
                "multibagger_case": {"potential": potential, "why": "w"}, "final_view": {"conclusion": "c"}}
    answers = {"A": ans("AVOID", "High", "Cheap"), "B": ans("KEEP ON EYE", "High", "Fair"),
               "C": ans("BUY ON DIPS", "Medium", "Expensive"), "D": ans("KEEP ON EYE", "High", "Cheap")}
    t = watch.keep_on_eye_table(eye, answers)
    assert list(t["symbol"]) == ["C", "D", "B", "A"] and list(t["rank"]) == [1, 2, 3, 4]
    assert len(watch.keep_on_eye_table(eye, {})) == 0 and len(watch.keep_on_eye_table({}, {})) == 0


def test_failed_answer_is_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "ASK_DIR", tmp_path)
    monkeypatch.setattr(ai, "run_claude_web", lambda *a, **k: (None, "Claude Code is not installed or not on PATH"))
    row = scan_frame([{"company_name": "Good One"}]).iloc[0].to_dict()
    r = watch.research_row(row, None, pd.DataFrame({"isin": []}))
    assert r["status"].startswith("Failed") and not list(tmp_path.glob("*.json"))
