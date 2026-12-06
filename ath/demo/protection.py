"""Read and display pending Demo protection for a position."""
from .adapter import DemoSource
from ath.live.adapters import SourceError
from ath.live.config import Config
from ath.live.metrics import optional


def read_open_protection(key, secret):
    try:
        return DemoSource(key, secret, Config(), None).private("um/algo/openAlgoOrders", 40)
    except (SourceError, ValueError, KeyError, ArithmeticError, TypeError):
        return None


def protection_lines(orders, symbol, side, mode="BOTH"):
    expected = "SELL" if side == "LONG" else "BUY"
    prices = {"TP": [], "SL": []}
    unknown = set()
    if not isinstance(orders, list):
        unknown.update(prices)
        orders = []
    for order in orders:
        if not isinstance(order, dict) or not order.get("symbol"):
            unknown.update(prices)
            continue
        if order["symbol"] != symbol:
            continue
        kind = order.get("orderType") or order.get("type")
        if not kind:
            unknown.update(prices)
            continue
        label = {"TAKE_PROFIT": "TP", "TAKE_PROFIT_MARKET": "TP",
                 "STOP": "SL", "STOP_MARKET": "SL"}.get(kind)
        if not label:
            continue
        if not order.get("positionSide") or not order.get("side"):
            unknown.add(label)
            continue
        if order["positionSide"] != mode or order["side"] != expected:
            continue
        if mode == "BOTH" and all(order.get(field) not in (True, "true")
                                 for field in ("closePosition", "reduceOnly")):
            if any(field not in order for field in ("closePosition", "reduceOnly")):
                unknown.add(label)
            continue
        trigger = optional(order.get("triggerPrice"))
        if trigger is None or trigger <= 0:
            unknown.add(label)
        else:
            prices[label].append(f"{trigger:f}")
    return [
        f"{icon} {label}: " + (", ".join(values) + (" · Có lệnh chưa xác minh" if label in unknown else "")
                              if values else "Chưa xác minh" if label in unknown else "Chưa đặt")
        for label, icon, values in (("TP", "🎯", prices["TP"]), ("SL", "🛡️", prices["SL"]))
    ]
