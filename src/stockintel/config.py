"""User settings in data/config.json. Unset values stay None: nothing is assumed about the user's
capital, risk tolerance or limits."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = ROOT / "data" / "config.json"
DEFAULTS = {
    "minimum_market_cap_cr": None, "maximum_pe": None, "minimum_roce_pct": 15, "minimum_roe_pct": 15,
    "minimum_revenue_growth_pct": 10, "minimum_opm_growth_pp": 0, "minimum_eps_growth_pct": 10,
    "minimum_net_profit_growth_pct": 10, "maximum_debt_to_equity": 1.0, "minimum_order_book_to_revenue": None,
    "minimum_sector_score": None, "minimum_fundamental_score": 60, "minimum_overall_score": None,
    "minimum_liquidity_turnover_cr": 1.0, "excluded_sectors": [], "excluded_security_categories": [],
    "risk_tolerance": None, "investment_horizon": None, "maximum_stock_allocation_pct": None,
    "maximum_sector_allocation_pct": None, "available_capital": None, "portfolio_risk_limit_pct": None,
}


def load(path: Path = CONFIG_FILE) -> dict:
    stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {**DEFAULTS, **stored}


def save(values: dict, path: Path = CONFIG_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({k: values.get(k, v) for k, v in DEFAULTS.items()}, indent=2), encoding="utf-8")
