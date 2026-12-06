"""Position lifecycle reconciliation. Times are exchange milliseconds."""
from decimal import Decimal
from .metrics import number


def key(symbol, side):
    return f"{symbol}:{side}"


def start_segment(position, now, reason, *, sample_at):
    pnl = position["row"]["pnl"]
    position.update(segment=position.get("segment", 0) + 1, mae=pnl, mfe=pnl,
                    mae_at=sample_at, mfe_at=sample_at,
                    segment_started_at=now, last_reset_at=now, reset_reason=reason)
    return position


def new_position(row, now, ident, opened=None, *, reason="FIRST_OBSERVATION"):
    position = dict(id=ident, symbol=row["symbol"], side=row["side"], observed=now, opened=opened,
                    adopted=False, risk=None, last_observation_at=now,
                    lifetime_mae=row["pnl"], lifetime_mfe=row["pnl"], quality="VALID", row=row)
    return start_segment(position, now, reason, sample_at=now)


def fill_transitions(old, new, fills):
    """Validate the complete position path before accepting any inferred transition."""
    side = old["side"]
    if new and new["mode"] != old["mode"]:
        return None
    signed = number(old["quantity"]) * (1 if side == "LONG" else -1)
    expected = number(new["quantity"]) * (1 if new["side"] == "LONG" else -1) if new else Decimal(0)
    zeros, opened, changed = False, None, False
    for trade in fills:
        if trade["time"] <= old.get("anchor", -1) or trade["positionSide"] != old["mode"]:
            continue
        if trade["side"] not in {"BUY", "SELL"}:
            return None
        delta = number(trade["qty"]) * (1 if trade["side"] == "BUY" else -1)
        if delta == 0 or number(trade["qty"]) <= 0:
            return None
        after = signed + delta
        changed = True
        if signed and (not after or (signed > 0) != (after > 0)):
            zeros = True
            opened = trade["time"] if after else None
        elif not signed and after:
            opened = trade["time"]
        if old["mode"] == "LONG" and after < 0 or old["mode"] == "SHORT" and after > 0:
            return None
        signed = after
    return (zeros, opened, changed) if signed == expected else None


def reconcile(previous, snapshot, next_id):
    if snapshot["positions"] is None:
        return {k: dict(v, quality="STALE") for k, v in previous.items()}, [], next_id
    active, archived = {}, []
    rows = dict(snapshot["positions"])
    bad = set(snapshot.get("bad_positions", []))
    full = snapshot.get("positions_complete", True)
    now = snapshot["at"]
    for ident, old in sorted(previous.items()):
        symbol, side = old["symbol"], old["side"]
        if ident in bad or symbol in bad:
            active[ident] = dict(old, quality="ERROR")
            rows.pop(ident, None)
            continue
        current = rows.pop(ident, None)
        opposite = key(symbol, "SHORT" if side == "LONG" else "LONG")
        if current is None and old["row"]["mode"] == "BOTH":
            candidate = rows.get(opposite)
            if candidate and candidate["mode"] == "BOTH":
                current = rows.pop(opposite)
        if current is None and not full:
            active[ident] = dict(old, quality="UNRESOLVED")
            continue
        history = snapshot.get("fills", {}).get(symbol)
        try:
            changes = fill_transitions(old["row"], current, history) if history is not None else None
        except (ValueError, KeyError, TypeError, ArithmeticError):
            changes = None
        # A complete flat snapshot proves the current leg is absent even if the exact close time is unknown.
        if current is None or (changes and changes[0]):
            archived.append(dict(old, closed_observed=now))
            if current is not None:
                next_id += 1
                active[key(symbol, current["side"])] = new_position(
                    current, now, next_id, changes[1], reason="LIFECYCLE_REOPENED")
        elif changes is None:
            active[ident] = dict(old, quality="UNRESOLVED", latest=current)
        else:
            current_state = dict(old, row=current, quality="VALID", last_observation_at=now)
            current_state.pop("latest", None)
            pnl = number(current["pnl"])
            if changes[2] or number(current["quantity"]) != number(old["row"]["quantity"]):
                reason = ("QUANTITY_CHANGED" if number(current["quantity"]) != number(old["row"]["quantity"])
                          else "FILLS_CHANGED_EXPOSURE")
                start_segment(current_state, now, reason, sample_at=now)
                current_state["risk"] = None
            else:
                if pnl < number(old["mae"]):
                    current_state.update(mae=str(pnl), mae_at=now)
                if pnl > number(old["mfe"]):
                    current_state.update(mfe=str(pnl), mfe_at=now)
            current_state.update(lifetime_mae=str(min(number(old["lifetime_mae"]), pnl)),
                                 lifetime_mfe=str(max(number(old["lifetime_mfe"]), pnl)))
            active[ident] = current_state
    for ident, row in sorted(rows.items()):
        next_id += 1
        active[ident] = new_position(row, now, next_id)
    return active, archived, next_id
