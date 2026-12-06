from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path
import re


def positive(value):
    if isinstance(value, (bool, float)):
        raise ValueError("Expected an exact decimal")
    result = Decimal(value)
    if not result.is_finite() or result <= 0:
        raise ValueError("Expected a finite positive decimal")
    if len(result.as_tuple().digits) > 24 or not -18 <= result.adjusted() <= 18:
        raise ValueError("Decimal outside supported range")
    return result


@dataclass(frozen=True)
class Market:
    price: Decimal
    step: Decimal
    min_quantity: Decimal
    min_notional: Decimal


@dataclass(frozen=True)
class Config:
    account: str
    owner: int
    chat: int
    max_notional: Decimal
    markets: dict[str, Market]

    @classmethod
    def load(cls, path: Path):
        data = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
        if not isinstance(data, dict) or not isinstance(data.get("markets"), dict):
            raise ValueError("Expected a configuration object with a markets object")
        account = data["account"]
        if not isinstance(account, str) or not re.fullmatch(r"[a-z0-9_-]{1,64}", account):
            raise ValueError("Invalid Dry Run account")
        owner, chat = data["owner"], data["chat"]
        if any(type(value) is not int or value <= 0 for value in (owner, chat)):
            raise ValueError("Invalid Owner or private chat ID")
        markets = {}
        for symbol, market in data["markets"].items():
            if not re.fullmatch(r"[A-Z0-9]{1,20}", symbol):
                raise ValueError("Invalid symbol")
            markets[symbol] = Market(*(positive(market[key]) for key in
                                      ("price", "step", "min_quantity", "min_notional")))
        if not markets:
            raise ValueError("Missing symbol allowlist")
        return cls(account, owner, chat, positive(data["max_notional"]), markets)
