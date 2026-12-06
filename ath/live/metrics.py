"""Pure monitoring calculations, shared by Live and replay."""
from decimal import Decimal
import math
from .intelligence.calculations import atr_wilder


def number(value):
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Expected finite decimal")
    return result


def optional(value):
    try:
        return number(value)
    except (ValueError, ArithmeticError):
        return None


def coverage(row, orders):
    if orders is None:
        return "UNKNOWN", None, None
    candidates = [o for o in orders if o["symbol"] == row["symbol"]
                  and o["side"] == ("SELL" if row["side"] == "LONG" else "BUY")
                  and o["mode"] == row["mode"] and o["type"] in {"STOP", "STOP_MARKET", "TRAILING_STOP_MARKET"}]
    if any(o.get("safe") is None for o in candidates):
        return "UNKNOWN", None, None
    candidates = [o for o in candidates if o["safe"]]
    whole = [o for o in candidates if o["whole"]]
    if whole:
        return "FULL", Decimal(1), whole[0] if len(candidates) == 1 else None
    if len(candidates) > 1:
        return "UNKNOWN", None, None
    if not candidates:
        return "NONE", Decimal(0), None
    order = candidates[0]
    if order["remaining"] is None:
        return "UNKNOWN", None, None
    ratio = min(number(order["remaining"]) / number(row["quantity"]), Decimal(1))
    return ("FULL" if ratio == 1 else "PARTIAL" if ratio > 0 else "NONE"), ratio, order


def market_metrics(candles, windows, min_candles):
    if len(candles) < min_candles:
        return None
    if any(b[0] - a[0] != 60_000 for a, b in zip(candles, candles[1:])):
        return None
    highs, lows, closes = ([number(c[i]) for c in candles] for i in (1, 2, 3))
    if any(h < l or not l <= c <= h or l <= 0 for h, l, c in zip(highs, lows, closes)):
        return None
    atr = atr_wilder(candles, period=14, interval_ms=60000)
    returns = [math.log(float(b / a)) for a, b in zip(closes, closes[1:])]
    fast = slow = sum(r * r for r in returns[:14]) / 14
    for value in returns[14:]:
        fast = .80 * fast + .20 * value * value
        slow = .96 * slow + .04 * value * value
    short, long = windows
    return {
        "atr": atr, "ratio": number(math.sqrt(fast / slow)) if slow else None,
        "short_return": number(sum(returns[-short:])), "long_return": number(sum(returns[-long:])),
    }


def giveback_metrics(position, config):
    pnl, mfe = number(position["row"]["pnl"]), number(position["mfe"])
    minimum = optional(config.thresholds.get("mfe_min"))
    return {
        "giveback": (mfe - pnl) / mfe if mfe > 0 else None,
        "giveback_state": ("UNKNOWN" if minimum is None else
                           "ARMED" if mfe > 0 and mfe >= minimum else "NOT_ARMED"),
    }


def evaluate(position, snapshot, config):
    row = position["row"]
    pnl = number(row["pnl"])
    risk = optional(position["risk"])
    cover, ratio, stop = coverage(row, snapshot.get("orders"))
    candles = snapshot.get("candles", {}).get(row["symbol"], [])
    timely = candles and 0 <= snapshot["at"] - (candles[-1][0] + 60_000) <= config.stale * 1000
    market = market_metrics(candles, config.windows, config.min_candles) if timely else None
    mark = optional(row.get("mark"))
    trigger = optional(stop.get("trigger")) if stop and stop["working"] == "MARK_PRICE" else None
    direction = 1 if row["side"] == "LONG" else -1
    return {
        "coverage": cover, "coverage_ratio": ratio,
        "mae": number(position["mae"]), "mfe": number(position["mfe"]),
        **giveback_metrics(position, config),
        "r": pnl / risk if risk and risk > 0 else None,
        "atr": market["atr"] if market else None,
        "atr_distance": direction * (mark - trigger) / market["atr"]
        if market and market["atr"] > 0 and mark and trigger and trigger > 0 else None,
        "ewma": market["ratio"] if market else None,
        "adverse_short": -direction * market["short_return"] if market else None,
        "adverse_long": -direction * market["long_return"] if market else None,
    }
