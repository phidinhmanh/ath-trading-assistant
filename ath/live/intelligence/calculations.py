"""Pure close-bar calculations, with no clocks or I/O."""
from decimal import Decimal


def validated(candles, interval_ms):
    if type(interval_ms) is not int or interval_ms <= 0:
        raise ValueError("Invalid candle interval")
    rows = []
    for candle in candles:
        at, high, low, close = candle
        if type(at) is not int:
            raise ValueError("Invalid candle timestamp")
        h, l, c = (Decimal(str(v)) for v in (high, low, close))
        if any(not v.is_finite() for v in (h, l, c)) or not 0 < l <= c <= h:
            raise ValueError("Invalid candle prices")
        if rows and at - rows[-1][0] != interval_ms:
            raise ValueError("CANDLE_GAP")
        rows.append((at, h, l, c))
    return rows


def atr_wilder(candles, period=14, interval_ms=60000):
    if type(period) is not int or period < 1:
        raise ValueError("Invalid ATR period")
    rows = validated(candles, interval_ms)
    if len(rows) < period + 1:
        return None
    tr = [max(b[1] - b[2], abs(b[1] - a[3]), abs(b[2] - a[3])) for a, b in zip(rows, rows[1:])]
    result = sum(tr[:period]) / period
    for value in tr[period:]:
        result = ((period - 1) * result + value) / period
    return result


def efficiency_ratio(candles, period=20, interval_ms=60000):
    rows = validated(candles, interval_ms)
    if len(rows) < period + 1:
        return None
    closes = [r[3] for r in rows[-period-1:]]
    path = sum(abs(b - a) for a, b in zip(closes, closes[1:]))
    change = closes[-1] - closes[0]
    return {"value": abs(change) / path if path else Decimal(0), "change": change,
            "flat": not path}


def cusum_step(state, previous, close, previous_atr, direction, config):
    state = dict(state)
    if previous_atr is None or previous_atr <= 0:
        state.update(quality="WARMING_UP", reason="CUSUM_WARMUP")
        return state, None
    adverse = -direction * (close / previous).ln()
    value = max(Decimal(0), Decimal(str(state.get("value", 0)))
                + adverse / (previous_atr / previous) - Decimal(config.cusum_k))
    active, event = state.get("active", False), None
    if not active and value >= Decimal(config.cusum_h):
        active, event = True, "CUSUM_PRESSURE"
    elif active and value < Decimal(config.cusum_h) * Decimal(config.cusum_recovery):
        active, event = False, "CUSUM_EASING"
    state.update(value=str(value), active=active, quality="VALID",
                 reason="CUSUM_PRESSURE" if active else "CUSUM_EASING" if event else "CUSUM_NORMAL")
    return state, event


def dc_step(state, close, direction, delta):
    state = dict(state)
    phase = state.get("phase", "NEUTRAL")
    high = max(Decimal(str(state.get("high", close))), close)
    low = min(Decimal(str(state.get("low", close))), close)
    event, turn = None, None
    if phase in {"NEUTRAL", "UP"} and close <= high * (1 - delta):
        phase, turn, high, low = "DOWN", -1, close, close
    elif phase in {"NEUTRAL", "DOWN"} and close >= low * (1 + delta):
        phase, turn, high, low = "UP", 1, close, close
    if turn is not None:
        event = "DC_FAVOURABLE_REVERSAL" if turn == direction else "DC_ADVERSE_REVERSAL"
    state.update(phase=phase, high=str(high), low=str(low), quality="VALID",
                 reason=event or "DC_TRACKING")
    if event:
        state["last_event"] = event
    return state, event
