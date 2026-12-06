"""Read-only Binance Portfolio Margin USDⓈ-M position client."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hmac
import json
from html import escape
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class Position:
    symbol: str
    side: str
    quantity: Decimal
    unrealized_pnl: Decimal
    liquidation_price: Decimal | None = None

    entry_price: Decimal | None = None
    mark_price: Decimal | None = None
    notional: Decimal | None = None
    leverage: Decimal | None = None
    opened_at_ms: int | None = None

    def heading(self):
        trend = "📈" if self.side == "LONG" else "📉"
        side = {"LONG": "BUY", "SHORT": "SELL"}.get(self.side, self.side)
        return f"{trend} <b>{escape(self.symbol)}</b> · <b>{escape(side)}</b>"

    def pnl_line(self):
        rounded = self.unrealized_pnl.quantize(Decimal("1"))
        icon = "🟢" if rounded > 0 else "🔴" if rounded < 0 else "⚪"
        value = f"{rounded:+.0f}" if rounded else "0"
        return f"{icon} PnL: <b>{value} USDT</b>"

    def detail(self):
        def display(value, suffix=""):
            return f"{value:.0f}{suffix}" if value is not None else "N/A"

        opened = "N/A"
        if self.opened_at_ms is not None:
            opened = datetime.fromtimestamp(
                self.opened_at_ms / 1000, timezone(timedelta(hours=7))
            ).strftime("%Y-%m-%d %H:%M:%S")
        value = f"{abs(self.notional):.0f} USDT" if self.notional is not None else "N/A"
        return "\n".join((
            self.heading(),
            self.pnl_line(),
            f"📦 Contracts: <code>{self.quantity:f}</code>  ·  Leverage: <code>{display(self.leverage, 'x')}</code>",
            f"🎯 Entry Price: <code>{display(self.entry_price)}</code>",
            f"📍 Mark Price: <code>{display(self.mark_price)}</code>",
            f"💰 Position Value: <code>{value}</code>",
            f"⚠️ Liquidation Price: <b>{display(self.liquidation_price)}</b>",
            f"🕒 Trade Opened: <code>{opened}</code>",
        ))


def positive_field(row, key):
    raw = row.get(key)
    if raw in (None, ""):
        return None
    value = Decimal(raw)
    return value if value.is_finite() and value > 0 else None


@dataclass(frozen=True)
class AccountBalance:
    equity: Decimal
    available: Decimal | None
    initial_margin: Decimal
    maintenance_margin: Decimal
    status: str

    def detail(self):
        available = f"{self.available:.0f} USD" if self.available is not None else "N/A"
        return "\n".join((
            "💰 <b>Số dư danh mục</b>",
            "<i>LIVE · Portfolio Margin</i>",
            "",
            f"💼 Tổng tài sản ròng: <b>{self.equity:.0f} USD</b>",
            f"💵 Số dư khả dụng: <b>{available}</b>",
            f"🧾 Ký quỹ ban đầu: <code>{self.initial_margin:.0f} USD</code>",
            f"🛡️ Ký quỹ duy trì: <code>{self.maintenance_margin:.0f} USD</code>",
            f"📋 Trạng thái: <b>{escape(self.status)}</b>",
        ))


class PortfolioMarginReader:
    def __init__(self, key, secret, *, open_url=None):
        if not key or not secret:
            raise ValueError("Portfolio Margin requires BINANCE_API_KEY and BINANCE_API_SECRET")
        self._key = key
        self._secret = secret
        self._open = open_url or build_opener(NoRedirect()).open

    def _signed_get(self, path):
        with self._open("https://api.binance.com/api/v3/time", timeout=8) as response:
            timestamp = int(json.load(response)["serverTime"])
        query = f"timestamp={timestamp}&recvWindow=5000"
        signature = hmac.digest(self._secret.encode(), query.encode(), "sha256").hex()
        request = Request(
            "https://papi.binance.com" + path + "?" + query + "&signature=" + signature,
            headers={"X-MBX-APIKEY": self._key},
        )
        with self._open(request, timeout=8) as response:
            return json.load(response)

    def fetch_balance(self):
        data = self._signed_get("/papi/v1/account")

        def money(field, *, optional=False):
            raw = data.get(field)
            if optional and raw in (None, ""):
                return None
            amount = Decimal(raw)
            if not amount.is_finite():
                raise ValueError(f"Invalid Portfolio Margin field: {field}")
            return amount

        return AccountBalance(
            equity=money("accountEquity"),
            available=money("totalAvailableBalance", optional=True),
            initial_margin=money("accountInitialMargin"),
            maintenance_margin=money("accountMaintMargin"),
            status=data["accountStatus"],
        )

    def fetch_positions(self):
        rows = self._signed_get("/papi/v1/um/positionRisk")
        if not isinstance(rows, list):
            raise ValueError("Unexpected Portfolio Margin positions response")

        result = []
        for row in rows:
            amount = Decimal(row["positionAmt"])
            if amount == 0:
                continue
            side = row["positionSide"]
            if side == "BOTH":
                side = "LONG" if amount > 0 else "SHORT"
            if side not in {"LONG", "SHORT"} or not amount.is_finite():
                raise ValueError("Invalid Portfolio Margin position")
            pnl = Decimal(row["unRealizedProfit"])
            if not pnl.is_finite():
                raise ValueError("Invalid Portfolio Margin PnL")
            entry = positive_field(row, "entryPrice")
            mark = positive_field(row, "markPrice")
            raw_notional = row.get("notional")
            notional = Decimal(raw_notional) if raw_notional not in (None, "") else None
            if notional is None or not notional.is_finite() or notional == 0:
                notional = abs(amount) * mark if mark is not None else None
            result.append(Position(
                row["symbol"], side, abs(amount), pnl,
                liquidation_price=positive_field(row, "liquidationPrice"),
                entry_price=entry, mark_price=mark, notional=notional,
                leverage=positive_field(row, "leverage"),
                opened_at_ms=int(positive_field(row, "openTime") or 0) or None,
            ))
        return result
