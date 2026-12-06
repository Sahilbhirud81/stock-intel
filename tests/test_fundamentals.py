import datetime as dt

import openpyxl
import pandas as pd
import pytest

from stockintel import fincalc as fc
from stockintel import fundamentals as f

YEARS = [dt.datetime(y, 3, 31) for y in range(2021, 2027)]
QUARTERS = [dt.datetime(2025, 6, 30), dt.datetime(2025, 9, 30), dt.datetime(2025, 12, 31), dt.datetime(2026, 3, 31),
            dt.datetime(2026, 6, 30), dt.datetime(2026, 9, 30)]


def make_export(path, company="Test Engineering Ltd", revenue=(100, 120, 150, 180, 220, 270), cfo=None):
    """A workbook laid out like a screener.in export. Test fixture only: invented figures."""
    rev = list(revenue)
    rows = [
        ["COMPANY NAME", company], ["LATEST VERSION", 2.1], [],
        ["META"], ["Number of shares", 10.0], ["Face Value", 10], ["Current Price", 500], [],
        ["PROFIT & LOSS"], ["Report Date", *YEARS],
        ["Sales", *rev],
        ["Raw Material Cost", *[r * 0.5 for r in rev]], ["Change in Inventory", *[2] * 6],
        ["Power and Fuel", *[r * 0.05 for r in rev]], ["Other Mfr. Exp", *[r * 0.05 for r in rev]],
        ["Employee Cost", *[r * 0.1 for r in rev]], ["Selling and admin", *[r * 0.05 for r in rev]],
        ["Other Expenses", *[r * 0.05 for r in rev]], ["Other Income", *[3] * 6],
        ["Depreciation", *[5] * 6], ["Interest", *[4] * 6],
        ["Profit before tax", *[r * 0.2 + 2 + 3 - 5 - 4 for r in rev]], ["Tax", *[r * 0.05 for r in rev]],
        ["Net profit", *[r * 0.15 - 4 for r in rev]], ["Dividend Amount", *[1] * 6], [],
        ["Quarters"], ["Report Date", *QUARTERS],
        ["Sales", 60, 62, 66, 70, 72, 80], ["Expenses", 50, 51, 54, 56, 57, 62], ["Other Income", *[1] * 6],
        ["Depreciation", *[1.5] * 6], ["Interest", *[1] * 6], ["Profit before tax", 8.5, 9.5, 10.5, 12.5, 13.5, 16.5],
        ["Tax", *[2] * 6], ["Net profit", 6.5, 7.5, 8.5, 10.5, 11.5, 14.5],
        ["Operating Profit", 10, 11, 12, 14, 15, 18], [],
        ["BALANCE SHEET"], ["Report Date", *YEARS],
        ["Equity Share Capital", *[10] * 6], ["Reserves", 40, 52, 68, 88, 112, 142],
        ["Borrowings", 30, 30, 28, 26, 24, 20], ["Other Liabilities", *[20] * 6], ["Total", 100, 112, 126, 144, 166, 192],
        ["Net Block", *[50] * 6], ["Capital Work in Progress", *[5] * 6], ["Investments", *[5] * 6],
        ["Other Assets", 40, 52, 66, 84, 106, 132], ["Total", 100, 112, 126, 144, 166, 192],
        ["Receivables", 20, 24, 30, 36, 44, 54], ["Inventory", 15, 18, 22, 27, 33, 40],
        ["Cash & Bank", *[5] * 6], ["No. of Equity Shares", *[10000000] * 6], ["New Bonus Shares"], ["Face value", *[10] * 6], [],
        ["CASH FLOW:"], ["Report Date", *YEARS],
        ["Cash from Operating Activity", *(cfo or [r * 0.14 for r in rev])],
        ["Cash from Investing Activity", *[-8] * 6], ["Cash from Financing Activity", *[-4] * 6],
        ["Net Cash Flow", *[1] * 6], [],
        ["PRICE:", 100, 150, 200, 300, 400, 500], [],
        ["DERIVED:"], ["Adjusted Equity Shares in Cr", *[1.0] * 6],
    ]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data Sheet"
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


UNIVERSE = pd.DataFrame({"stock_id": ["INE000A01011", "INE000B01019"], "nse_symbol": ["TESTENG", "OTHER"],
                         "company_name": ["Test Engineering Limited", "Other Company Limited"]})


# ---- formulas ---------------------------------------------------------------

def test_growth_handles_missing_zero_and_negative_bases():
    assert fc.growth(120, 100) == pytest.approx(20)
    assert fc.growth(50, 100) == pytest.approx(-50)
    assert fc.growth(10, -5) is None and fc.why(10, -5) == "N/M"     # loss to profit: not meaningful
    assert fc.growth(10, 0) is None and fc.why(10, 0) == "N/M"
    assert fc.growth(None, 100) is None and fc.why(None, 100) == "N/A"
    assert fc.growth(float("nan"), 100) is None


def test_cagr():
    assert fc.cagr(200, 100, 3) == pytest.approx(25.992, abs=0.001)
    assert fc.cagr(100, -50, 3) is None and fc.cagr(-10, 100, 3) is None and fc.cagr(100, 100, 0) is None


def test_margin_points_and_returns():
    assert fc.margin(30, 200) == 15 and fc.margin(30, 0) is None
    assert fc.points_change(18.0, 15.5) == 2.5                       # percentage points, not percent
    assert fc.roe(20, 110, 90) == 20                                 # average equity 100
    assert fc.roe(20, -5, -5) is None                                # negative equity: not meaningful
    assert fc.roce(30, 150, 150) == 20


def test_ladder_missing_scores_zero():
    assert fc.ladder(None, [(20, 10)]) == 0 and fc.ladder(25, [(20, 10), (10, 5)]) == 10
    assert fc.ladder(12, [(20, 10), (10, 5)]) == 5 and fc.ladder(1, [(20, 10), (10, 5)]) == 0


# ---- import -----------------------------------------------------------------

def test_parse_screener_export(tmp_path):
    p = f.parse_screener(make_export(tmp_path / "x.xlsx"))
    assert p["company_name"] == "Test Engineering Ltd"
    assert p["annual"]["period_end"].tolist()[0] == "2021-03-31" and len(p["annual"]) == 6
    assert p["annual"]["revenue"].tolist() == [100, 120, 150, 180, 220, 270]
    assert p["annual"]["total_assets"].iloc[-1] == 192 and p["annual"]["operating_cash_flow"].iloc[0] == 14
    assert len(p["quarterly"]) == 6 and p["quarterly"]["operating_profit"].iloc[-1] == 18


def test_parse_rejects_other_workbooks(tmp_path):
    wb = openpyxl.Workbook()
    wb.save(tmp_path / "bad.xlsx")
    with pytest.raises(ValueError):
        f.parse_screener(tmp_path / "bad.xlsx")


def test_match_company_by_symbol_then_name():
    assert f.match_company("TESTENG", None, UNIVERSE)["stock_id"] == "INE000A01011"
    assert f.match_company("Test Engineering", "Test Engineering Ltd", UNIVERSE)["stock_id"] == "INE000A01011"
    assert f.match_company("Unknown", "Nobody Ltd", UNIVERSE) is None


def test_import_is_add_only_and_logs_restatements(tmp_path, monkeypatch):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    annual, quarterly = tmp_path / "annual.csv", tmp_path / "quarterly.csv"
    monkeypatch.setattr(f, "RESTATEMENTS_FILE", tmp_path / "restatements.csv")
    make_export(inbox / "TESTENG.xlsx")
    first = f.import_inbox(UNIVERSE, inbox, annual, quarterly)[0]
    assert first["status"] == "IMPORTED" and first["annual_added"] == 6 and first["quarterly_added"] == 6
    again = f.import_inbox(UNIVERSE, inbox, annual, quarterly)[0]
    assert again["annual_added"] == 0 and again["restatements"] == 0
    make_export(inbox / "TESTENG.xlsx", revenue=(100, 120, 150, 180, 220, 300))       # last year changed
    third = f.import_inbox(UNIVERSE, inbox, annual, quarterly)[0]
    stored = pd.read_csv(annual)
    assert stored["revenue"].iloc[-1] == 270                                           # original kept
    assert third["restatements"] >= 1 and (tmp_path / "restatements.csv").exists()
    make_export(inbox / "Mystery.xlsx", company="Mystery Corp")
    assert [r["status"] for r in f.import_inbox(UNIVERSE, inbox, annual, quarterly)] == ["UNMATCHED", "IMPORTED"]


# ---- metrics, flags, score ----------------------------------------------------

@pytest.fixture
def parsed(tmp_path):
    return f.parse_screener(make_export(tmp_path / "x.xlsx"))


def test_derived_annual_lines(parsed):
    a = f.derive_annual(parsed["annual"])
    last = a.iloc[-1]
    assert last["operating_profit"] == pytest.approx(270 + 2 - 270 * 0.8)            # 56
    assert last["opm_pct"] == pytest.approx(56 / 270 * 100)
    assert last["total_equity"] == 152 and last["debt_to_equity"] == pytest.approx(20 / 152)
    assert last["eps"] == pytest.approx(270 * 0.15 - 4)                               # 1 crore shares
    assert last["roe_pct"] == pytest.approx((270 * 0.15 - 4) / ((152 + 122) / 2) * 100)
    assert last["ebit"] == pytest.approx(270 * 0.2 + 2 + 3 - 5)
    assert pd.isna(a.iloc[0]["roe_pct"]) is False                                     # first year uses closing equity


def test_metrics(parsed):
    m = f.metrics(parsed["annual"], parsed["quarterly"])
    assert m["revenue_cagr_3y"] == pytest.approx(fc.cagr(270, 150, 3))
    assert m["revenue_cagr_5y"] == pytest.approx(fc.cagr(270, 100, 5))
    assert m["q_opm_pct"] == pytest.approx(22.5) and m["q_opm_prev_pct"] == pytest.approx(15 / 72 * 100)
    assert m["q_opm_change_yoy_pp"] == pytest.approx(22.5 - 11 / 62 * 100)
    assert m["q_revenue_yoy_pct"] == pytest.approx((80 / 62 - 1) * 100)
    assert m["consecutive_opm_rising_quarters"] == 5
    assert m["ttm_net_profit"] == pytest.approx(45) and m["ttm_eps"] == pytest.approx(45)
    assert m["np_down_two_quarters"] is False


def test_financial_company_skips_non_comparable_ratios(parsed):
    m = f.metrics(parsed["annual"], parsed["quarterly"], financial_company=True)
    assert m["opm_pct"] is None or pd.isna(m["opm_pct"])
    assert (m["debt_to_equity"] is None or pd.isna(m["debt_to_equity"])) and m["consecutive_opm_rising_quarters"] is None
    assert fc.ok(m["roe_pct"])


def test_red_flags_clean_and_dirty(tmp_path, parsed):
    assert f.red_flags(parsed["annual"]) == []
    bad = f.parse_screener(make_export(tmp_path / "bad.xlsx", cfo=[14, 16, 20, -5, -8, -12]))
    flags = f.red_flags(bad["annual"])
    assert any("Negative operating cash flow" in x for x in flags)
    assert any("under 50% of net profit" in x for x in flags)
    assert any("Profit rose while operating cash flow fell" in x for x in flags)


def test_score_is_transparent_and_missing_scores_zero(parsed):
    m = f.metrics(parsed["annual"], parsed["quarterly"])
    s = f.score(m, [], technical_score=80, sector_score_45=36, price=450)
    assert s["parts"]["revenue_growth"] == 10            # 3-year CAGR about 21.6%
    assert s["parts"]["opm_improvement"] == 10           # +4.8 points year on year
    assert s["parts"]["technical_strength"] == 8 and s["parts"]["sector_growth"] == 8
    assert s["parts"]["order_book_visibility"] == 0 and "order_book_visibility" in s["unavailable"]
    assert s["pe"] == pytest.approx(10) and s["overall_score"] == pytest.approx(sum(s["parts"].values()))
    assert 0 <= s["fundamental_score"] <= 100
    empty = f.score({}, [])
    assert empty["overall_score"] == 0 and "technical_strength" in empty["unavailable"]
