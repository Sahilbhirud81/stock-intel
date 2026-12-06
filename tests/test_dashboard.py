import json
import re

import pandas as pd

from stockintel import dashboard


def test_rows_keep_only_existing_columns_and_blank_missing_values():
    df = pd.DataFrame({"a": ["x", "y"], "b": [1.23456, float("nan")]})
    t = dashboard._rows(df, [("a", "A", "text"), ("b", "B", "num"), ("zz", "Not there", "num")])
    assert [c["label"] for c in t["columns"]] == ["A", "B"]
    assert t["rows"] == [["x", 1.2346], ["y", None]]
    assert dashboard._rows(None, [("a", "A", "text")])["rows"] == []


def test_page_embeds_valid_json_and_cannot_be_broken_by_text_in_the_data(tmp_path, monkeypatch):
    nasty = {"generated": "2026-01-01T00:00:00", "note": "</script><script>alert(1)</script>"}
    monkeypatch.setattr(dashboard, "collect", lambda: nasty)
    html = dashboard.build(tmp_path / "d.html").read_text(encoding="utf-8")
    block = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert json.loads(block) == nasty                       # the data block ends where it should
    assert html.count("<script") == 2 and "__DATA__" not in html
    assert "not live" in html and "guaranteed" in html      # the standing caveats are on the page
