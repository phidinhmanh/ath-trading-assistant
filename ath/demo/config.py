from dataclasses import dataclass
import json
import os
import re

from ath.live.metrics import number


@dataclass(frozen=True)
class DemoConfig:
    symbols: frozenset[str]
    max_notional: str
    market_drift_bps: str
    order_limit_10s: int
    order_limit_1m: int

    @classmethod
    def load(cls, path=None):
        raw = path.read_text(encoding="utf-8") if path is not None else os.getenv("ATH_DEMO_CONFIG_JSON")
        if path is not None or raw:
            try:
                data = json.loads(raw)
            except ValueError:
                raise ValueError("Invalid Demo configuration JSON") from None
            if not isinstance(data, dict) or data.get("owner_has_demo_ui") is not True:
                raise ValueError("Confirm owner_has_demo_ui in Demo configuration")
            if data.get("owner_verified_demo_alerts") is not True:
                raise ValueError("Verify the Demo bot notification channel before enabling trading")
        else:
            data = {
                "symbols": [symbol.strip().upper() for symbol in
                            os.getenv("ATH_DEMO_SYMBOLS", "BTCUSDT,ETHUSDT").split(",")],
                "max_notional": os.getenv("ATH_DEMO_MAX_NOTIONAL", "").strip() or "100",
                "max_market_price_drift_bps": "25",
                "order_limit_10s": 1,
                "order_limit_1m": 4,
            }
        symbols = data.get("symbols")
        if not isinstance(symbols, list) or not symbols or any(
            not isinstance(s, str) or not re.fullmatch(r"[A-Z0-9]{1,20}", s) for s in symbols
        ):
            raise ValueError("Configure a nonempty Demo symbol allowlist")
        try:
            maximum = number(data["max_notional"])
            drift = number(data["max_market_price_drift_bps"])
            short, long = data["order_limit_10s"], data["order_limit_1m"]
        except (KeyError, ArithmeticError, ValueError, TypeError) as exc:
            raise ValueError("Configure Demo notional, price drift and order limits") from exc
        if maximum <= 0 or not 0 < drift < 10000 or not (
            type(short) is type(long) is int and 0 < short <= long
        ):
            raise ValueError("Invalid Demo limits")
        return cls(frozenset(symbols), str(maximum), str(drift), short, long)
