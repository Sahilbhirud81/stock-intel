import hashlib
from decimal import Decimal

import pytest

from stockintel import portfolio as p


@pytest.fixture
def files(tmp_path):
    h = tmp_path / "holdings.csv"
    h.write_text("supplied_symbol,quantity,average_cost,supplied_ltp\nAAA,10,100.00,120.00\nBBB,5,200.00,210.00\n")
    return h, tmp_path / "txn.csv"


def rec(files, *args, **kw):
    h, t = files
    return p.record_transaction(*args, path=t, holdings_path=h, **kw)


def now(files):
    h, t = files
    return {x.supplied_symbol: x for x in p.current_holdings(t, h)}


def test_no_transactions_means_baseline(files):
    assert {k: (v.quantity, v.average_cost) for k, v in now(files).items()} == \
        {"AAA": (10, Decimal("100.00")), "BBB": (5, Decimal("200.00"))}


def test_buy_adds_a_lot_and_reweights_cost(files):
    rec(files, "AAA", "buy", 10, "140", date="2026-12-08")
    assert now(files)["AAA"].quantity == 20 and now(files)["AAA"].average_cost == Decimal("120")
    h, t = files
    assert [lot["date"] for lot in p.positions(t, h)["AAA"]["lots"]] == ["baseline", "2026-12-08"]


def test_partial_sale_is_first_in_first_out_with_realised_profit(files):
    rec(files, "AAA", "buy", 10, "140", date="2026-12-08")
    rec(files, "AAA", "sell", 15, "150", date="2026-12-09")
    h, t = files
    pos = p.positions(t, h)["AAA"]
    assert pos["realized_pl"] == Decimal("550")                 # 10 x (150-100) + 5 x (150-140)
    assert now(files)["AAA"].quantity == 5 and now(files)["AAA"].average_cost == Decimal("140")


def test_full_sale_removes_the_holding_and_new_stock_can_be_added(files):
    rec(files, "BBB", "sell", 5, "250")
    rec(files, "CCC", "buy", 3, "50")
    assert set(now(files)) == {"AAA", "CCC"} and now(files)["CCC"].supplied_ltp is None


def test_split_and_bonus_keep_invested_value(files):
    rec(files, "AAA", "split", 5)                               # 1 share becomes 5
    assert now(files)["AAA"].quantity == 50 and now(files)["AAA"].average_cost == Decimal("20")
    rec(files, "BBB", "bonus", 1)                               # 1:1 bonus
    assert now(files)["BBB"].quantity == 10 and now(files)["BBB"].invested == Decimal("1000.00")


def test_impossible_transactions_are_rejected_and_not_written(files):
    for args in (("AAA", "sell", 11, "100"), ("ZZZ", "sell", 1, "10"), ("AAA", "buy", 0, "10"),
                 ("AAA", "buy", 1, None), ("AAA", "buy", 1.5, "10"), ("AAA", "hold", 1, "10")):
        with pytest.raises(ValueError):
            rec(files, *args)
    assert not files[1].exists()


def test_baseline_file_is_never_modified(files):
    before = hashlib.sha256(files[0].read_bytes()).hexdigest()
    rec(files, "AAA", "buy", 1, "10")
    rec(files, "AAA", "sell", 2, "10")
    assert hashlib.sha256(files[0].read_bytes()).hexdigest() == before
