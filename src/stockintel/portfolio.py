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


# ---- transactions after the baseline -------------------------------------------
# The baseline file is never edited. Purchases, sales, splits and bonuses are appended to
# transactions.csv, and current holdings are worked out from baseline + transactions.

TRANSACTIONS_FILE = DATA_DIR / "transactions.csv"
TXN_COLUMNS = ["date", "symbol", "side", "quantity", "price", "note", "recorded_at"]
SIDES = ("BUY", "SELL", "SPLIT", "BONUS")


def load_transactions(path: Path | None = None) -> list[dict]:
    path = path or TRANSACTIONS_FILE
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return sorted(rows, key=lambda r: (r["date"], r["recorded_at"]))


def record_transaction(symbol: str, side: str, quantity, price=None, date: str | None = None,
                       note: str = "", path: Path | None = None, holdings_path: Path | None = None) -> dict:
    """Append one confirmed transaction. Rejects anything that cannot be true.

    BUY/SELL: quantity = shares, price = price per share.
    SPLIT:    quantity = new shares per old share (5 for a 1-into-5 split); price ignored.
    BONUS:    quantity = bonus shares per share held (1 for a 1:1 bonus); price ignored.
    """
    import datetime as dt
    path = path or TRANSACTIONS_FILE
    side, symbol = side.upper(), symbol.strip().upper()
    if side not in SIDES:
        raise ValueError(f"side must be one of {SIDES}")
    qty = Decimal(str(quantity))
    if qty <= 0:
        raise ValueError("quantity must be positive")
    if side in ("BUY", "SELL"):
        if price is None or Decimal(str(price)) <= 0:
            raise ValueError("price per share is required for BUY and SELL")
        if qty != qty.to_integral_value():
            raise ValueError("share quantity must be a whole number")
    held = {h.supplied_symbol: h for h in current_holdings(path, holdings_path)}
    if side != "BUY" and symbol not in held:
        raise ValueError(f"{symbol} is not a current holding")
    if side == "SELL" and qty > held[symbol].quantity:
        raise ValueError(f"cannot sell {qty} of {symbol}: only {held[symbol].quantity} held")
    row = {"date": date or dt.date.today().isoformat(), "symbol": symbol, "side": side, "quantity": str(qty),
           "price": "" if price is None or side in ("SPLIT", "BONUS") else str(Decimal(str(price))),
           "note": note, "recorded_at": dt.datetime.now().isoformat(timespec="seconds")}
    dt.date.fromisoformat(row["date"])
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=TXN_COLUMNS)
        if new_file:
            w.writeheader()
        w.writerow(row)
    return row


def positions(txn_path: Path | None = None, holdings_path: Path | None = None) -> dict:
    """Per symbol: open purchase lots (first in, first out) and realised profit from sales.

    The baseline is one lot per holding at its average cost, with no purchase date.
    """
    book = {h.supplied_symbol: {"lots": [{"date": "baseline", "quantity": Decimal(h.quantity), "cost": h.average_cost}],
                                "realized_pl": Decimal(0), "supplied_ltp": h.supplied_ltp}
            for h in load_holdings(holdings_path or HOLDINGS_FILE)}
    for t in load_transactions(txn_path):
        entry = book.setdefault(t["symbol"], {"lots": [], "realized_pl": Decimal(0), "supplied_ltp": None})
        qty = Decimal(t["quantity"])
        if t["side"] == "BUY":
            entry["lots"].append({"date": t["date"], "quantity": qty, "cost": Decimal(t["price"])})
        elif t["side"] == "SELL":
            price, left = Decimal(t["price"]), qty
            for lot in entry["lots"]:
                take = min(lot["quantity"], left)
                entry["realized_pl"] += take * (price - lot["cost"])
                lot["quantity"] -= take
                left -= take
                if left == 0:
                    break
            entry["lots"] = [lot for lot in entry["lots"] if lot["quantity"] > 0]
        else:
            factor = qty if t["side"] == "SPLIT" else 1 + qty
            for lot in entry["lots"]:
                lot["quantity"] *= factor
                lot["cost"] /= factor
    return book


def current_holdings(txn_path: Path | None = None, holdings_path: Path | None = None) -> list[Holding]:
    """Holdings today: baseline plus recorded transactions. Fully sold positions drop out."""
    out = []
    for symbol, entry in positions(txn_path, holdings_path).items():
        qty = sum((lot["quantity"] for lot in entry["lots"]), Decimal(0))
        if qty <= 0:
            continue
        cost = sum((lot["quantity"] * lot["cost"] for lot in entry["lots"]), Decimal(0)) / qty
        out.append(Holding(symbol, int(qty), cost, entry["supplied_ltp"]))
    return out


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
