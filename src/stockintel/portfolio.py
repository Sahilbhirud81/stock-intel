"""Baseline portfolio import and reconciliation against broker-reported totals.

The baseline files are read-only inputs. Discrepancies are reported, never corrected.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "portfolio"
HOLDINGS_FILE = DATA_DIR / "baseline_holdings.csv"
BROKER_FILE = DATA_DIR / "baseline_broker_totals.json"

CENT = Decimal("0.01")
# Broker shows average cost and LTP rounded to 2 decimals, so each can be off by up to 0.005.
ROUNDING_PER_SHARE = Decimal("0.005")


@dataclass(frozen=True)
class Holding:
    supplied_symbol: str
    quantity: int
    average_cost: Decimal
    supplied_ltp: Decimal

    @property
    def invested(self) -> Decimal:
        return self.quantity * self.average_cost

    @property
    def market_value(self) -> Decimal:
        return self.quantity * self.supplied_ltp

    @property
    def unrealized_pl(self) -> Decimal:
        return self.market_value - self.invested


@dataclass(frozen=True)
class Check:
    name: str
    calculated: Decimal
    broker: Decimal
    tolerance: Decimal

    @property
    def difference(self) -> Decimal:
        return self.calculated - self.broker

    @property
    def status(self) -> str:
        return "MATCH" if abs(self.difference) <= self.tolerance else "DISCREPANCY"


def q(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def load_holdings(path: Path = HOLDINGS_FILE) -> list[Holding]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = [
            Holding(r["supplied_symbol"].strip(), int(r["quantity"]),
                    Decimal(r["average_cost"]), Decimal(r["supplied_ltp"]))
            for r in csv.DictReader(f)
        ]
    symbols = [h.supplied_symbol for h in rows]
    duplicates = sorted({s for s in symbols if symbols.count(s) > 1})
    if duplicates:
        raise ValueError(f"Duplicate symbols in baseline: {duplicates}")
    return rows


def load_broker_totals(path: Path = BROKER_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def reconcile(holdings: list[Holding], broker: dict) -> list[Check]:
    invested = sum((h.invested for h in holdings), Decimal(0))
    value = sum((h.market_value for h in holdings), Decimal(0))
    pl = value - invested
    shares = sum(h.quantity for h in holdings)
    # Largest error that 2-decimal rounding of per-share figures can explain.
    tol = q(ROUNDING_PER_SHARE * shares) + CENT
    ret = pl / invested * 100
    return [
        Check("Holdings count", Decimal(len(holdings)), Decimal(broker["holdings_count"]), Decimal(0)),
        Check("Total invested", q(invested), Decimal(broker["total_invested"]), tol),
        Check("Market value at supplied LTP", q(value), Decimal(broker["current_market_value"]), tol),
        Check("Unrealized profit", q(pl), Decimal(broker["unrealized_profit"]), 2 * tol),
        Check("Overall return %", q(ret), Decimal(broker["overall_return_pct"]), CENT),
    ]


def report() -> str:
    holdings = load_holdings()
    checks = reconcile(holdings, load_broker_totals())
    lines = ["Baseline reconciliation (supplied LTPs are historical, not verified current prices)", ""]
    lines.append(f"{'Check':<32}{'Calculated':>14}{'Broker':>14}{'Diff':>10}  {'Allowed':>8}  Status")
    for c in checks:
        lines.append(f"{c.name:<32}{c.calculated:>14}{c.broker:>14}{c.difference:>10}  {c.tolerance:>8}  {c.status}")
    lines.append("")
    lines.append("'Allowed' is the largest gap that the broker's 2-decimal rounding of per-share figures can explain.")
    return "\n".join(lines)
