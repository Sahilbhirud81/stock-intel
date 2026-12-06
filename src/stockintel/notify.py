"""Optional notifications after the daily run: Telegram and/or email.

Credentials come only from environment variables (or a local `.env` file that Git ignores).
Nothing is sent unless you set them. See `.env.example`.
"""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / ".env"
TELEGRAM_LIMIT = 4000


def load_env(path: Path = ENV_FILE) -> None:
    """Read KEY=VALUE lines from .env into the environment. Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def channels() -> list[str]:
    load_env()
    out = []
    if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        out.append("telegram")
    if all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "NOTIFY_EMAIL_TO")):
        out.append("email")
    return out


def send_telegram(text: str) -> None:
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat, "text": text[:TELEGRAM_LIMIT]}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Telegram refused the message (HTTP {r.status_code})")   # never echo the token


def send_email(subject: str, text: str) -> None:
    msg = EmailMessage()
    msg["Subject"], msg["From"] = subject, os.environ.get("NOTIFY_EMAIL_FROM") or os.environ["SMTP_USER"]
    msg["To"] = os.environ["NOTIFY_EMAIL_TO"]
    msg.set_content(text)
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=30) as s:
        s.starttls()
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        s.send_message(msg)


def send(subject: str, text: str) -> dict:
    """Send on every configured channel. Returns {channel: 'sent' or the error}."""
    result = {}
    for ch in channels():
        try:
            send_telegram(f"{subject}\n\n{text}") if ch == "telegram" else send_email(subject, text)
            result[ch] = "sent"
        except Exception as exc:
            result[ch] = f"failed: {type(exc).__name__}: {exc}"
    return result


def daily_message() -> tuple[str, str]:
    """Short summary of the portfolio and the actions that need attention."""
    from . import review
    hold, _ = review.analyse()
    s = review.summary(hold)
    date = s["price_dates"][-1]
    lines = [f"Close of {date} (exchange closing prices, not live)",
             f"Value Rs {s['market_value']:,.0f} | day P&L Rs {s['day_pl']:,.0f} | overall Rs {s['unrealized_pl']:,.0f} ({s['return_pct']:.2f}%)"]
    urgent = hold[hold["recommended_action"].isin(["EXIT", "REDUCE", "PARTIAL PROFIT BOOKING", "ADD", "ADD ON CORRECTION"])]
    lines.append("")
    lines += [f"{r.recommended_action}: {r.company_name}" for r in urgent.itertuples()] or ["No research action today."]
    down = hold[hold["trend"] == "Downtrend"]["supplied_symbol"].tolist()
    if down:
        lines += ["", "In a price downtrend: " + ", ".join(down)]
    waiting = int((hold["recommended_action"] == "WAIT").sum())
    if waiting:
        lines += ["", f"{waiting} holding(s) have no financial statements loaded, so no opinion is given for them."]
    lines += ["", "Research support only. Nothing here is a guaranteed outcome, and no order is placed for you."]
    return f"Stock Intel: {date}", "\n".join(lines)
