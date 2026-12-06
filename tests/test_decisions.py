from stockintel import decisions as d

UP = {"close": 104, "dma_50": 100, "dma_200": 90, "atr_14": 3, "rsi_14": 58, "low_20d": 97, "high_52w": 120,
      "trend": "Uptrend"}
DOWN = {**UP, "close": 80, "dma_50": 90, "dma_200": 100, "low_20d": 78, "trend": "Downtrend"}
GOOD = {"revenue_cagr_3y": 22, "net_profit_cagr_3y": 30, "roe_pct": 24, "roce_pct": 28, "q_opm_change_yoy_pp": 2.0,
        "np_down_two_quarters": False}
WEAK = {"revenue_cagr_3y": 2, "net_profit_cagr_3y": -5, "roe_pct": 6, "roce_pct": 7, "q_opm_change_yoy_pp": -3.0,
        "np_down_two_quarters": True}


def s(v):
    return {"fundamental_score": v}


def test_no_fundamentals_gives_a_price_only_view_that_says_so():
    out = d.decide({**UP, "ma_50_above_200": True, "ma_cross": "50 DMA above 200 DMA"}, None, [], None)
    assert out["action"] == "ADD" and out["basis"] == "Price only"
    assert any("financial statements are not loaded" in r for r in out["reasons"])
    assert d.decide({"close": 100}, None, [], None)["action"] == "WAIT"           # no price history: no view


def test_price_only_rules():
    up = {**UP, "ma_50_above_200": True}
    assert d.price_only({**up, "close": 112})["action"] == "ADD ON CORRECTION"     # uptrend, away from the 50 DMA
    assert d.price_only({**up, "close": 130, "rsi_14": 82})["action"] == "HOLD"    # stretched
    assert d.price_only({**up, "volume_bias": "Selling", "volume_signal": "Selling surge"})["action"] == "ADD ON CORRECTION"
    assert d.price_only(DOWN)["action"] == "HOLD WITH CAUTION"
    assert d.price_only({**DOWN, "recent_death_cross": True})["action"] == "REDUCE"
    assert d.price_only({**DOWN, "volume_bias": "Selling", "volume_signal": "x"})["action"] == "REDUCE"
    mixed = {**UP, "close": 95, "trend": "Above 200 DMA, mixed"}
    assert d.price_only(mixed)["action"] == "HOLD"
    assert d.price_only({**mixed, "recent_death_cross": True})["action"] == "HOLD WITH CAUTION"
    assert d.price_only(up, weight_pct=20, max_stock_weight_pct=10)["action"] == "PARTIAL PROFIT BOOKING"
    assert d.price_only(DOWN)["action"] != "EXIT"                                  # price alone never says exit


def test_strong_business_paths():
    assert d.decide(UP, GOOD, [], s(80))["action"] == "ADD"
    assert d.decide({**UP, "close": 112}, GOOD, [], s(80))["action"] == "ADD ON CORRECTION"
    assert d.decide({**UP, "close": 130, "rsi_14": 82}, GOOD, [], s(80))["action"] == "HOLD"
    weak_price = d.decide(DOWN, GOOD, [], s(80))
    assert weak_price["action"] == "HOLD" and "averaging down" in weak_price["reasons"][0]   # never auto-average


def test_deterioration_paths():
    flags = ["a", "b", "c"]
    assert d.decide(DOWN, WEAK, flags, s(20))["action"] == "EXIT"
    assert d.decide(UP, WEAK, flags, s(20))["action"] == "REDUCE"           # not a downtrend: reduce, not exit
    assert d.decide(UP, WEAK, [], s(30))["action"] == "REDUCE"
    assert d.decide(UP, {**WEAK, "np_down_two_quarters": False}, [], s(30))["action"] == "HOLD WITH CAUTION"
    assert d.decide(UP, {**GOOD}, [], s(55))["action"] == "HOLD"
    assert d.decide(DOWN, {**GOOD}, [], s(55))["action"] == "HOLD WITH CAUTION"


def test_profit_or_loss_on_the_position_is_not_an_input():
    import inspect
    assert not {"average_cost", "unrealized_pl", "invested"} & set(inspect.signature(d.decide).parameters)


def test_concentration_rule_only_when_limit_is_configured():
    assert d.decide(UP, GOOD, [], s(80), weight_pct=14.5)["action"] == "ADD"
    out = d.decide(UP, GOOD, [], s(80), weight_pct=14.5, max_stock_weight_pct=10)
    assert out["action"] == "PARTIAL PROFIT BOOKING"
    assert d.suggested_trim(16, 14.5, 10) == (5, 11) and d.suggested_trim(1, 14.5, 10) == (0, 1)


def test_levels_have_methods_and_need_data():
    lv = d.levels(UP)
    assert lv["support"]["value"] == 100 and lv["support"]["method"] == "50-day average"
    assert lv["technical_invalidation"]["value"] == 90 and lv["pullback_entry_zone"]["value"] == (100, 103)
    assert lv["target_1"]["type"] == "Target scenario" and all("method" in v for v in lv.values())
    assert d.levels({"close": 100, "dma_50": None}) == {}                  # no invented levels
    assert d.levels(DOWN)["technical_invalidation"]["value"] == 75


def test_positive_and_negative_evidence_shown_together():
    out = d.decide(DOWN, {**GOOD, "roe_pct": 5}, ["Interest coverage below 2"], s(55))
    assert out["positives"] and out["negatives"]
