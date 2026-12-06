"""Advance an Owner-confirmed Demo plan. The execution lock serializes all steps."""
from decimal import Decimal

from ath.live.adapters import SourceError
from ath.live.alerts import NOTICE_LEVELS, enqueue
from ath.live.metrics import number, optional
from .adapter import ENTRY, Rejected
from .execution import TERMINAL, positive, step_value


def prepare_protection(kind, side, price, state, protection):
    if kind not in ENTRY or set(protection) != {"SL", "TP"}:
        raise Rejected("Trade Plan cần cả TP=PRICE và SL=PRICE")
    reference = positive(price if kind == "LIMIT" else state["mark"], "Entry reference")
    clean = {}
    for leg, raw in protection.items():
        trigger = step_value(positive(raw, leg), state["filters"]["PRICE_FILTER"], "Price", exact=True)
        above = (side == "LONG") == (leg == "TP")
        if trigger == reference or (trigger > reference) != above:
            raise Rejected(f"{leg} nằm sai phía so với giá Entry tham chiếu")
        clean[leg] = format(trigger, "f")
    return clean


def record(execution, intent, state, reason=None, *, alert=None):
    plan = intent["plan"]
    if (plan["state"], plan.get("reason")) == (state, reason):
        return
    plan.update(state=state, reason=reason)
    now = int(execution.wall() * 1000)
    with execution.store.transaction() as db:
        execution.store.save(db, intent)
        execution.store.decision(db, now, dict(action="TRADE_PLAN", id=intent["id"],
                                               state=state, reason=reason, symbol=intent["symbol"]))
        if alert:
            event_id = f"plan:{intent['id']}:{reason}"
            text = (f"{NOTICE_LEVELS[alert]} · {intent['symbol']} {intent['side']}\n"
                    f"Kế hoạch giao dịch: {reason}.\n"
                    f"Xem kế hoạch: /order {intent['id']} · Kiểm tra trên Binance Demo.")
            enqueue(db, event_id, alert, text, now)


def active_protection(order, child):
    payload = child["payload"]
    return (
        order.get("clientAlgoId") == child["id"]
        and order.get("symbol") == child["symbol"]
        and order.get("algoStatus") == "NEW"
        and (order.get("orderType") or order.get("type")) == child["kind"]
        and all(order.get(key) == payload[key] for key in ("side", "positionSide", "workingType"))
        and order.get("closePosition") in (True, "true")
        and optional(order.get("triggerPrice")) == number(payload["triggerPrice"])
    )


def advance(execution, intent, status, positions):
    plan = intent["plan"]
    order_state = intent.get("exchange_state")
    executed = optional(intent.get("executed"))
    if intent["state"] == "REJECTED" or (order_state in TERMINAL and executed == 0):
        record(execution, intent, "NO_ENTRY", "Entry không khớp")
        return
    if intent["state"] != "ACCEPTED":
        record(execution, intent, "AWAIT_ENTRY", "Chưa xác minh kết quả Entry")
        return
    if order_state not in TERMINAL:
        if executed is not None and executed > 0:
            record(execution, intent, "PARTIAL_ENTRY", "Entry khớp một phần và vẫn còn treo; SL chưa được xác minh",
                   alert="CRITICAL")
        return
    if executed is None or executed <= 0 or status.get("last_success") != status.get("at"):
        return

    symbol, side = intent["symbol"], intent["side"]
    position = positions.get(f"{symbol}:{side}")
    if not position:
        if plan.get("lifecycle") is not None:
            record(execution, intent, "FAILED", "Vị thế đã đóng trước khi xác minh đủ TP/SL")
        return
    if position["quality"] != "VALID":
        return
    if (plan.get("lifecycle", position["id"]) != position["id"]
            or number(position["row"]["quantity"]) != executed):
        record(execution, intent, "FAILED", "Vòng đời hoặc lượng vị thế đã đổi; dừng bảo vệ tự động",
               alert="CRITICAL")
        return

    try:
        fresh = execution.source.fresh_state(symbol)
        if (fresh["hedge"] is not False or not fresh["position"]
                or fresh["position"].get("positionSide") != "BOTH"
                or number(fresh["position"]["positionAmt"]) != (executed if side == "LONG" else -executed)
                or fresh["exchange_at"] - status["at"] > 10_000 or fresh["exchange_at"] < status["at"]):
            return
        if any(order.get("reduceOnly") not in (True, "true") for order in fresh["orders"]):
            # The Entry may still appear in a delayed open-orders snapshot.
            return
        history = execution.source.trades(symbol, intent["confirm_exchange_at"], fresh["exchange_at"])
        if not history:
            return
        quantity = sum((number(fill["qty"]) for fill in history), Decimal(0))
        if (any(str(fill.get("orderId")) != intent["exchange_id"]
                or fill.get("side") != intent["payload"]["side"] or fill.get("positionSide") != "BOTH"
                for fill in history)
                or quantity > executed):
            record(execution, intent, "FAILED", "Không xác minh được vị thế thuộc riêng Entry của kế hoạch",
                   alert="CRITICAL")
            return
        if quantity < executed:
            return
        plan["lifecycle"] = position["id"]
        for leg, kind in (("SL", "STOP_MARKET"), ("TP", "TAKE_PROFIT_MARKET")):
            ident = plan["children"].get(leg)
            if ident:
                with execution.store.transaction() as db:
                    child = execution.store.get(db, ident)
                if child and any(active_protection(order, child) for order in fresh["algo"]):
                    continue
                severity = "CRITICAL" if leg == "SL" else "WARNING"
                if not child or child["state"] == "REJECTED" or child.get("exchange_state") in {
                    "CANCELED", "EXPIRED", "REJECTED", "FINISHED", "TRIGGERED"
                }:
                    record(execution, intent, "FAILED", f"{leg} không còn hiệu lực hoặc bị từ chối", alert=severity)
                else:
                    record(execution, intent, f"AWAIT_{leg}", f"Chưa xác minh được {leg} trên sàn", alert=severity)
                return
            try:
                prepared = execution._prepare(kind, symbol, side, None, plan["prices"][leg], fresh, status, positions)
            except Rejected:
                record(execution, intent, "FAILED", f"Không thể đặt {leg}; kiểm tra giá, vị thế và lệnh đang mở",
                       alert="CRITICAL" if leg == "SL" else "WARNING")
                return
            try:
                execution.source.check_order_budget()
            except Rejected:
                return  # No POST was attempted. Wait for the order budget.
            child = dict(prepared, id=f"{intent['id']}-{leg.lower()}", kind=kind, symbol=symbol, side=side,
                         owner=intent["owner"], chat=intent["chat"], state="SUBMITTING", blocking=True,
                         parent=intent["id"])
            with execution.store.transaction() as db:
                execution._check_blocking(db, symbol, kind, position["id"])
                plan["children"][leg] = child["id"]
                plan.update(state=f"AWAIT_{leg}", reason=None)
                execution.store.save(db, intent)
                execution.store.save(db, child)
                execution.event(db, child, "PLAN_SUBMITTING")
            child = execution.submit_committed(child)
            severity = "CRITICAL" if leg == "SL" else "WARNING"
            if child["state"] == "REJECTED":
                record(execution, intent, "FAILED", f"{leg} bị từ chối, chưa xác minh phần bảo vệ", alert=severity)
            elif child["state"] == "UNKNOWN":
                record(execution, intent, f"AWAIT_{leg}", f"Chưa xác minh được {leg} trên sàn", alert=severity)
            return
        record(execution, intent, "VERIFIED", "Đã xác minh SL và TP đang hoạt động")
    except (Rejected, SourceError, KeyError, ValueError, TypeError, ArithmeticError):
        # Lack of proof never authorizes a POST or a duplicate attempt.
        return

