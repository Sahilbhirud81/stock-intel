"""Workbook structure and refresh behaviour, built from the real stored data."""
import openpyxl
import pandas as pd
import pytest

from stockintel import config, review, workbook


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    path = tmp_path_factory.mktemp("wb") / "Indian_Stock_Market_Intelligence.xlsx"
    frames = workbook.build_frames()
    workbook.write(frames, path)
    return path, frames, openpyxl.load_workbook(path)


def test_32_sheets_in_the_specified_order(built):
    _, _, wb = built
    assert wb.sheetnames == workbook.ORDER and len(wb.sheetnames) == 32


def test_every_data_sheet_has_exact_headers_and_a_table(built):
    _, _, wb = built
    for name in workbook.ORDER[1:]:
        ws = wb[name]
        header_row = 3 if name in workbook.NOT_BUILT or name in workbook.SHEET_NOTES else 1
        headers = [c.value for c in ws[header_row]][: len(workbook.SCHEMA[name])]
        assert headers == workbook.SCHEMA[name], name
        assert len(ws.tables) == 1, name
        assert ws.freeze_panes is not None, name


def test_portfolio_sheet_has_all_holdings_original_inputs_and_formulas(built):
    _, _, wb = built
    ws = wb["Portfolio_Holdings"]
    rows = {r[2]: r for r in ws.iter_rows(min_row=2, values_only=True) if r[0]}
    assert len(rows) == 31
    h = workbook.SCHEMA["Portfolio_Holdings"]
    assert rows["HSCL"][h.index("Quantity")] == 15 and rows["HSCL"][h.index("Average_Cost")] == 63.1
    assert str(rows["HSCL"][h.index("Current_Market_Value")]).startswith("=")
    assert rows["GLAND"][h.index("Recommended_Action")] in ("WAIT", "HOLD", "ADD", "ADD ON CORRECTION",
                                                              "HOLD WITH CAUTION", "REDUCE", "EXIT",
                                                              "PARTIAL PROFIT BOOKING")


def test_sheets_without_a_source_are_empty_and_say_so(built):
    _, frames, wb = built
    for name, note in workbook.NOT_BUILT.items():
        assert len(frames[name]) == 0 and wb[name]["A1"].value == note


def test_no_fundamental_values_without_imported_statements(built):
    _, frames, _ = built
    from stockintel import fundamentals
    if not fundamentals.ANNUAL_FILE.exists():
        assert len(frames["Financial_Annual"]) == 0 and len(frames["Fundamental_Analysis"]) == 0
        assert frames["Portfolio_Holdings"]["Fundamental_Score"].isna().all()
        from stockintel import decisions
        assert frames["Portfolio_Holdings"]["Recommended_Action"].isin(decisions.ACTIONS).all()   # price-only view


def test_dashboard_and_charts(built):
    _, frames, wb = built
    labels = [c.value for c in wb["Dashboard"]["A"] if c.value]
    assert "Portfolio value" in labels and "Rounding Bottom candidates" in labels
    assert len(wb["Dashboard"]._charts) >= 4


def test_data_dictionary_covers_every_column(built):
    _, frames, _ = built
    dd = frames["Data_Dictionary"]
    expected = sum(len(workbook.SCHEMA[s]) for s in workbook.ORDER[1:] if s != "Data_Dictionary")
    assert len(dd) == expected


def test_user_entries_are_read_back(built, tmp_path, monkeypatch):
    path, _, _ = built
    wb = openpyxl.load_workbook(path)
    cfg = wb["Configuration"]
    for row in cfg.iter_rows(min_row=2):
        if row[0].value == "maximum_stock_allocation_pct":
            row[1].value = 12
        if row[0].value == "risk_tolerance":
            row[1].value = "Medium"
    wl = wb["Watchlist"]
    for c, v in zip(wl[2], ["W1", "INE002A01018", "Reliance Industries Limited"]):
        c.value = v
    wl.cell(row=2, column=workbook.SCHEMA["Watchlist"].index("Personal_Notes") + 1).value = "my note"
    edited = tmp_path / "edited.xlsx"
    wb.save(edited)
    found = workbook.read_back(edited)
    assert found["config"]["maximum_stock_allocation_pct"] == 12 and found["config"]["risk_tolerance"] == "Medium"
    assert found["config"]["available_capital"] is None                      # never invented
    assert found["watchlist"].iloc[0]["Personal_Notes"] == "my note"
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(workbook, "WATCHLIST_FILE", tmp_path / "watchlist.csv")
    monkeypatch.setattr(review, "ACTION_LOG", tmp_path / "none.csv")
    real_save = config.save
    monkeypatch.setattr(config, "save", lambda values, path=tmp_path / "config.json": real_save(values, path))
    workbook.apply_read_back(found)
    assert pd.read_csv(tmp_path / "watchlist.csv")["Personal_Notes"].iloc[0] == "my note"
    import json
    assert json.loads((tmp_path / "config.json").read_text())["maximum_stock_allocation_pct"] == 12


def test_snapshots_are_append_only(tmp_path):
    rows = pd.DataFrame([{"price_date": "2026-12-04", "stock_id": "A", "quantity": 1, "close": 10.0, "market_value": 10.0,
                          "chg_1d_pct": 1.0, "unrealized_pl": 1.0, "fundamental_score": None, "technical_score": 50.0,
                          "recommended_action": "WAIT", "price_exchange": "NSE"}])
    f = tmp_path / "snap.csv"
    assert workbook.append_snapshot(rows, f) == 1
    assert workbook.append_snapshot(rows.assign(close=99.0), f) == 0          # same day is not rewritten
    assert pd.read_csv(f)["closing_price"].tolist() == [10.0]
    assert workbook.append_snapshot(rows.assign(price_date="2026-12-07"), f) == 1


def test_result_classification():
    c = workbook.classify_result
    assert c({"revenue_yoy_pct": 30, "net_profit_yoy_pct": 50, "opm_change_yoy_pp": 1}) == "Exceptional"
    assert c({"revenue_yoy_pct": 15, "net_profit_yoy_pct": 20, "opm_change_yoy_pp": 0.5}) == "Strong"
    assert c({"revenue_yoy_pct": -5, "net_profit_yoy_pct": -30, "opm_change_yoy_pp": -2}) == "Deteriorating"
    assert c({"revenue_yoy_pct": 12, "net_profit_yoy_pct": -8, "opm_change_yoy_pp": -2}) == "Mixed"
    assert c({"revenue_yoy_pct": None, "net_profit_yoy_pct": 5}) == "N/A"
