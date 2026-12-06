"""Snapshot-only research, persisted separately after the baseline commit."""
from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256
import json

from .calculations import atr_wilder, cusum_step, dc_step, efficiency_ratio, validated
from .config import INTERVALS
from ..metrics import coverage, optional


def identity(position, config):
    fingerprint = sha256(json.dumps(asdict(config), sort_keys=True).encode()).hexdigest()[:16]
    return f"demo:{position['symbol']}:{position['side']}:{position['id']}:{config.version}:{fingerprint}"


def ensure_tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS research_state (key TEXT PRIMARY KEY, body TEXT NOT NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS research_event (
        id TEXT PRIMARY KEY, environment TEXT NOT NULL, lifecycle TEXT NOT NULL,
        symbol TEXT NOT NULL, side TEXT NOT NULL, algorithm TEXT NOT NULL,
        kind TEXT NOT NULL, at INTEGER NOT NULL, version TEXT NOT NULL, body TEXT NOT NULL)""")


def get_state(db, key):
    row = db.execute("SELECT body FROM research_state WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}


def put_state(db, key, body):
    db.execute("INSERT OR REPLACE INTO research_state VALUES (?,?)", (key, json.dumps(body, sort_keys=True)))


def health_key(config):
    fingerprint = sha256(json.dumps(asdict(config), sort_keys=True).encode()).hexdigest()[:16]
    return f"demo:health:{config.version}:{fingerprint}"


def research_health(previous, snapshot, summaries):
    research = snapshot.get("research", {})
    errors = research.get("errors", {})
    blocked = "RESEARCH_BUDGET" in errors.values()
    count = previous.get("budget_blocked_consecutive", 0)
    same_blocked_snapshot = previous.get("at") == snapshot["at"] and previous.get("state") == "BUDGET_BLOCKED"
    count = count + int(not same_blocked_snapshot) if blocked else 0
    qualities = [item.get("quality") for summary in summaries for item in summary.get("atr", {}).values()]
    valid_1m = sum(summary.get("quality") == "VALID"
                   and summary.get("atr", {}).get("1m", {}).get("quality") == "VALID" for summary in summaries)
    if blocked:
        state = "BUDGET_BLOCKED"
    elif snapshot.get("positions") is None or errors or any(s.get("quality") not in {"VALID", "WARMING_UP"} for s in summaries) or any(
            q in {"STALE", "UNKNOWN"} for q in qualities):
        state = "DEGRADED"
    elif not summaries:
        state = "NO_POSITIONS"
    elif any(q == "WARMING_UP" for q in qualities) or any(
            s.get(name, {}).get("quality") == "WARMING_UP" for s in summaries for name in ("cusum", "dc", "er")):
        state = "WARMING_UP"
    else:
        state = "READY"
    return dict(at=snapshot["at"], state=state, position_count=len(summaries), valid_1m=valid_1m,
                budget_blocked_consecutive=count, errors=errors, reserve=research.get("reserve"),
                cycle_budget=research.get("cycle_budget"))


def closed_rows(raw, interval, cutoff):
    # Filtering uses the frozen snapshot cutoff, never wall time after fetching.
    rows = [c for c in raw if c[0] + interval <= cutoff]
    parsed = validated(rows, interval)
    if any(r[0] < 0 or r[0] % interval for r in parsed):
        raise ValueError("CANDLE_ALIGNMENT")
    return rows


def ready_rows(raw, interval, cutoff):
    rows = closed_rows(raw, interval, cutoff)
    if not rows:
        return rows, "WARMING_UP"
    expected = (cutoff // interval - 1) * interval
    return rows, "VALID" if rows[-1][0] == expected else "STALE"


def multi_atr(position, snapshot, config):
    symbol, at = position["symbol"], snapshot["at"]
    extra = snapshot.get("research", {}).get("candles", {}).get(symbol, {})
    _, _, stop = coverage(position["row"], snapshot.get("orders"))
    direction = 1 if position["side"] == "LONG" else -1
    mark = optional(position["row"].get("mark"))
    trigger = optional(stop.get("trigger")) if stop else None
    result = {}
    for timeframe, interval in INTERVALS.items():
        raw = snapshot.get("candles", {}).get(symbol, []) if timeframe == "1m" else extra.get(timeframe, [])
        item = dict(quality="WARMING_UP", reason="ATR_WARMUP", value=None, distance=None)
        try:
            rows, quality = ready_rows(raw, interval, at)
            item.update(quality=quality, last_closed=rows[-1][0] + interval if rows else None)
            if quality != "VALID":
                item["reason"] = "ATR_STALE" if quality == "STALE" else "ATR_WARMUP"
            else:
                value = atr_wilder(rows, config.atr_period, interval)
                item["value"] = str(value) if value is not None else None
                if value is None:
                    item.update(quality="WARMING_UP", reason="ATR_WARMUP")
                elif value == 0:
                    item.update(quality="UNKNOWN", reason="ATR_ZERO")
                elif stop is None or mark is None or mark <= 0 or trigger is None or trigger <= 0:
                    item["reason"] = "ATR_SL_UNKNOWN"
                elif stop.get("working") != "MARK_PRICE":
                    item["reason"] = "ATR_SOURCE_MISMATCH"
                else:
                    item.update(reason="ATR_READY", distance=str(direction * (mark - trigger) / value))
        except (ValueError, ArithmeticError, TypeError, IndexError):
            item.update(quality="UNKNOWN", reason="ATR_GAP_OR_INVALID")
        result[timeframe] = item
    return {"at": at, "quality": position["quality"], "timeframes": result}


def er_result(rows, config, position):
    ratio = efficiency_ratio(rows, config.er_period)
    if ratio is None:
        return {"quality": "WARMING_UP", "reason": "ER_WARMUP"}
    value, change = ratio["value"], ratio["change"]
    direction = 1 if position["side"] == "LONG" else -1
    if ratio["flat"]:
        regime, reason = "FLAT", "ER_FLAT"
    elif value >= Decimal(config.er_trend):
        regime = "TREND"
        reason = "ER_TREND_FAVOURABLE" if change * direction > 0 else "ER_TREND_ADVERSE"
    elif value <= Decimal(config.er_chop):
        regime, reason = "CHOP", "ER_CHOP"
    else:
        regime, reason = "MIXED", "ER_MIXED"
    ewma = optional(position.get("metrics", {}).get("ewma"))
    return dict(quality="VALID", reason=reason, regime=regime, value=str(value), change=str(change),
                volatility="UNKNOWN" if ewma is None else "HIGH" if ewma >= Decimal(config.ewma_high) else "NORMAL")


def advance_stream(rows, previous, position, config):
    """Only new closes generate events; old market history is warm-up, not position history."""
    state = json.loads(json.dumps(previous))
    direction, period = (1 if position["side"] == "LONG" else -1), config.atr_period
    events = []
    last = state.get("last_closed")
    if last is not None and rows[-1][0] + 60000 < last:
        raise ValueError("OUT_OF_ORDER_CANDLES")
    pending = [c for c in rows if last is not None and c[0] + 60000 > last]
    gap = bool(pending and pending[0][0] != last)
    if last is None or gap:
        latest = rows[-1]
        seed = atr_wilder(rows, period)
        return dict(last_closed=latest[0] + 60000, close=str(latest[3]), atr=str(seed) if seed is not None else None,
                    cusum={"value": "0", "active": False, "quality": "WARMING_UP",
                           "reason": "CUSUM_GAP" if gap else "CUSUM_WARMUP"},
                    dc={"phase": "NEUTRAL", "high": str(latest[3]), "low": str(latest[3]),
                        "quality": "WARMING_UP", "reason": "DC_GAP" if gap else "DC_WARMUP"},
                    observed_from=position["observed"], reset_at=latest[0] + 60000), events
    for candle in pending:
        _, high, low, close = candle
        high, low, close = (Decimal(str(v)) for v in (high, low, close))
        prior_close, prior_atr = Decimal(state["close"]), optional(state.get("atr"))
        state["cusum"], event = cusum_step(state.get("cusum", {}), prior_close, close, prior_atr, direction, config)
        if event:
            events.append(("cusum", event, candle[0] + 60000))
        state["dc"], event = dc_step(state.get("dc", {}), close, direction, Decimal(config.dc_delta))
        if event:
            state["dc"]["last_event_at"] = candle[0] + 60000
            events.append(("dc", event, candle[0] + 60000))
        tr = max(high - low, abs(high - prior_close), abs(low - prior_close))
        seed = atr_wilder([c for c in rows if c[0] <= candle[0]], period) if prior_atr is None else None
        state.update(close=str(close), atr=str(((period - 1) * prior_atr + tr) / period) if prior_atr is not None else
                     str(seed) if seed is not None else None, last_closed=candle[0] + 60000)
    return state, events


def process(store, snapshot, config):
    """One independent transaction. Caller must have committed the baseline first."""
    with store.transaction() as db:
        ensure_tables(db)
        positions = store.read(db, "positions", {})
        summaries = []
        for position in positions.values():
            prefix = identity(position, config)
            summary = dict(at=snapshot["at"], observed_from=position["observed"], lifecycle=position["id"],
                           quality=position["quality"], atr_period=config.atr_period, er_period=config.er_period,
                           errors=snapshot.get("research", {}).get("errors", {}))
            previous = get_state(db, prefix + ":stream")
            if position["quality"] != "VALID":
                summary.update(reason="POSITION_" + position["quality"])
            else:
                atr = multi_atr(position, snapshot, config)
                put_state(db, prefix + ":atr", atr)
                summary["atr"] = atr["timeframes"]
                try:
                    rows, quality = ready_rows(snapshot.get("candles", {}).get(position["symbol"], []), 60000, snapshot["at"])
                    if quality != "VALID":
                        summary.update(quality=quality, reason="INTEL_" + quality)
                    else:
                        er = er_result(rows, config, position)
                        stream, events = advance_stream(rows, previous, position, config)
                        put_state(db, prefix + ":er", er)
                        put_state(db, prefix + ":stream", stream)
                        put_state(db, prefix + ":cusum", dict(stream["cusum"], last_closed=stream["last_closed"]))
                        put_state(db, prefix + ":dc", dict(stream["dc"], last_closed=stream["last_closed"]))
                        summary.update(er=er, cusum=stream["cusum"], dc=stream["dc"], last_closed=stream["last_closed"])
                        for algorithm, kind, at in events:
                            event_id = sha256(f"{prefix}:{algorithm}:{kind}:{at}".encode()).hexdigest()
                            body = dict(id=event_id, lifecycle=position["id"], symbol=position["symbol"], side=position["side"],
                                        algorithm=algorithm, kind=kind, at=at, version=config.version,
                                        regime=er.get("regime", "UNKNOWN"), observed_at=snapshot["at"],
                                        historical=at < snapshot["at"] - 60000)
                            db.execute("INSERT OR IGNORE INTO research_event VALUES (?,?,?,?,?,?,?,?,?,?)",
                                       (event_id, "demo", str(position["id"]), position["symbol"], position["side"],
                                        algorithm, kind, at, config.version, json.dumps(body, sort_keys=True)))
                except (ValueError, ArithmeticError, TypeError, IndexError):
                    summary.update(quality="UNKNOWN", reason="INTEL_GAP_OR_INVALID")
            put_state(db, prefix + ":summary", summary)
            summaries.append(summary)
        previous_health = get_state(db, health_key(config))
        health = research_health(previous_health, snapshot, summaries)
        put_state(db, health_key(config), health)
    return health


def read_summary(store, position, config):
    with store.transaction() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_state'").fetchone():
            return {}
        return get_state(db, identity(position, config) + ":summary")


def read_health(store, config):
    with store.transaction() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_state'").fetchone():
            return {}
        return get_state(db, health_key(config))
