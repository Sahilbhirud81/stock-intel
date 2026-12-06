import hashlib
from decimal import Decimal

import pytest

from stockintel import portfolio as p


def test_baseline_has_31_unique_holdings():
    holdings = p.load_holdings()
    assert len(holdings) == 31
    assert len({h.supplied_symbol for h in holdings}) == 31


def test_quantities_and_costs_preserved_exactly():
    by = {h.supplied_symbol: h for h in p.load_holdings()}
    assert by["HSCL"].quantity == 15 and by["HSCL"].average_cost == Decimal("63.10")
    assert by["M&MFIN"].quantity == 15 and by["M&MFIN"].average_cost == Decimal("386.13")
    assert by["BHARATSE"].quantity == 90 and by["BHARATSE"].supplied_ltp == Decimal("219.68")


def test_holding_maths():
    h = p.Holding("X", 10, Decimal("100.50"), Decimal("120.25"))
    assert h.invested == Decimal("1005.00")
    assert h.market_value == Decimal("1202.50")
    assert h.unrealized_pl == Decimal("197.50")


def test_reconcile_reports_discrepancy_without_changing_inputs():
    holdings = [p.Holding("X", 10, Decimal("100"), Decimal("110"))]
    broker = {"holdings_count": 1, "total_invested": "1500.00", "current_market_value": "1100.00",
              "unrealized_profit": "100.00", "overall_return_pct": "10.00"}
    checks = {c.name: c for c in p.reconcile(holdings, broker)}
    assert checks["Total invested"].status == "DISCREPANCY"
    assert checks["Total invested"].difference == Decimal("-500.00")
    assert checks["Market value at supplied LTP"].status == "MATCH"
    assert holdings[0].average_cost == Decimal("100")


def test_duplicate_symbols_rejected(tmp_path):
    f = tmp_path / "h.csv"
    f.write_text("supplied_symbol,quantity,average_cost,supplied_ltp\nA,1,1,1\nA,2,2,2\n")
    with pytest.raises(ValueError):
        p.load_holdings(f)


def test_reconcile_does_not_modify_baseline_file():
    before = hashlib.sha256(p.HOLDINGS_FILE.read_bytes()).hexdigest()
    p.report()
    assert hashlib.sha256(p.HOLDINGS_FILE.read_bytes()).hexdigest() == before
