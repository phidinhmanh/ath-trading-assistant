"""Two-step Demo execution. Only this service calls the adapter's write port."""
from decimal import Decimal, ROUND_DOWN, localcontext
import json
from threading import RLock
import time
from uuid import uuid4

from ath.live.adapters import SourceError
from ath.live.metrics import number, optional
from ath.live.store import Store
from .adapter import CONDITIONAL, ENTRY, Rejected, UnknownResult

TERMINAL = {"REJECTED", "CANCELED", "EXPIRED", "EXPIRED_IN_MATCH", "FILLED"}
ACTIVE = {"PENDING_CONFIRMATION", "SUBMITTING", "ACCEPTED", "UNKNOWN"}
ENTRY_LIMIT_SETTING = "demo:max_notional"


class IntentStore(Store):
    def __init__(self, root, binding):
        super().__init__(root)
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS demo_intent (
                id TEXT PRIMARY KEY, symbol TEXT NOT NULL, state TEXT NOT NULL, body TEXT NOT NULL
            )""")
            if self.read(db, "account_binding") is not None:
                raise ValueError("Live state cannot be used for Demo")
            current = self.read(db, "demo_account_binding")
            if current is not None and current != binding:
                raise ValueError("Demo state belongs to a different credential")
            self.write(db, "demo_account_binding", binding)

    @staticmethod
    def get(db, ident):
        row = db.execute("SELECT body FROM demo_intent WHERE id=?", (ident,)).fetchone()
        return json.loads(row["body"]) if row else None

    @staticmethod
    def save(db, intent):
        db.execute("""INSERT INTO demo_intent VALUES (?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET state=excluded.state,body=excluded.body""",
                   (intent["id"], intent["symbol"], intent["state"], json.dumps(intent, sort_keys=True)))

    @staticmethod
    def leased(db, symbol=None):
        query = "SELECT body FROM demo_intent WHERE state IN ('SUBMITTING','UNKNOWN','ACCEPTED')"
        args = ()
        if symbol:
            query += " AND symbol=?"
            args = (symbol,)
        return [json.loads(row["body"]) for row in db.execute(query, args)
                if json.loads(row["body"]).get("blocking", True)]

    @staticmethod
    def active_plans(db):
        rows = db.execute("""SELECT body FROM demo_intent
            WHERE state IN ('ACCEPTED','SUBMITTING','UNKNOWN','REJECTED')
            AND json_extract(body,'$.plan.state') NOT IN ('VERIFIED','FAILED','NO_ENTRY') ORDER BY rowid""")
        return [json.loads(row["body"]) for row in rows]


def positive(value, label):
    try:
        amount = number(value)
    except (ValueError, ArithmeticError):
        raise Rejected(f"{label} must be a positive decimal") from None
    if amount <= 0 or len(amount.as_tuple().digits) > 24 or abs(amount.adjusted()) > 18:
        raise Rejected(f"{label} outside supported positive decimal range")
    return amount


def step_value(value, rule, prefix, *, exact):
    field = "tickSize" if prefix == "Price" else "stepSize"
    floor, ceiling = number(rule["min" + prefix]), number(rule["max" + prefix])
    step = positive(rule[field], field)
    with localcontext() as context:
        context.prec = 80
        rounded = (value / step).to_integral_value(rounding=ROUND_DOWN) * step
        if (exact and rounded != value) or rounded <= 0 or rounded < floor or (ceiling and rounded > ceiling):
            raise Rejected(f"{prefix} violates Demo filters")
        return rounded


class Execution:
    def __init__(self, store, source, monitor, config, *, clock=time.monotonic, wall=time.time):
        self.store, self.source, self.monitor, self.config = store, source, monitor, config
        self.clock, self.wall = clock, wall
        self.session = uuid4().hex
        # Also serializes the shared adapter's signed clock and rate budgets across symbols.
        self.lock = RLock()
        self.initialized = False

    def entry_limit(self):
        with self.lock, self.store.transaction() as db:
            override = self.store.read(db, ENTRY_LIMIT_SETTING)
            return (self.config.max_notional, "startup") if override is None else (override, "telegram")

    def set_entry_limit(self, value, owner, chat):
        override = None if value is None else format(positive(value, "max_notional"), "f")
        with self.lock, self.store.transaction() as db:
            before = self.store.read(db, ENTRY_LIMIT_SETTING)
            if before != override:
                self.store.write(db, ENTRY_LIMIT_SETTING, override)
                self.store.decision(db, int(self.wall() * 1000), dict(
                    action="DEMO_MAX_NOTIONAL_UPDATED", owner=owner, chat=chat,
                    previous=self.config.max_notional if before is None else before,
                    value=self.config.max_notional if override is None else override,
                    override=override is not None,
                ))
            return (self.config.max_notional, "startup") if override is None else (override, "telegram")

    def event(self, db, intent, action):
        self.store.decision(db, int(self.wall() * 1000), dict(
            action=action, id=intent["id"], symbol=intent["symbol"],
            intent_state=intent["state"], owner=intent["owner"],
        ))

    def _sync(self):
        self.monitor.sync(self.source)
        return self.monitor.read_status()

    def refresh(self):
        with self.lock:
            status, positions = self._sync()
            if not status.get("source_ok"):
                raise Rejected("Demo positions could not be reconciled")
            self._recover(positions, status)
            self.initialized = True
            return status, positions

    def _recover(self, positions, status):
        with self.store.transaction() as db:
            leased = self.store.leased(db)
        for intent in leased:
            if intent["state"] == "SUBMITTING":
                intent["state"] = "UNKNOWN"
                with self.store.transaction() as db:
                    self.store.save(db, intent)
                    self.event(db, intent, "RECOVER_SUBMITTING")
            self._lookup(intent, positions, status)

    def _lookup(self, intent, positions, status):
        try:
            order = self.source.lookup(intent)
            self._exchange_result(intent, order, positions, status)
        except (SourceError, UnknownResult, KeyError, ValueError, TypeError, ArithmeticError):
            # A not-found or unavailable read does not prove the earlier POST failed.
            return
        with self.store.transaction() as db:
            self.store.save(db, intent)

    @staticmethod
    def _exchange_result(intent, order, positions, status):
        alg = intent["kind"] in CONDITIONAL
        identity = order.get("clientAlgoId" if alg else "clientOrderId")
        if identity != intent["id"] or order.get("symbol") != intent["symbol"]:
            raise UnknownResult("Order lookup identity mismatch")
        exchange_state = order["algoStatus" if alg else "status"]
        child = order.get("child") if alg else None
        if child and (str(child.get("orderId")) != str(order.get("actualOrderId"))
                      or child.get("symbol") != intent["symbol"]):
            raise UnknownResult("Algo child lookup identity mismatch")
        executed = optional((child or order).get("executedQty"))
        intent.update(state="ACCEPTED", exchange_state=exchange_state,
                      child_state=child.get("status") if child else None,
                      executed=str(executed) if executed is not None else None,
                      exchange_id=str(order["algoId" if alg else "orderId"]))
        position = positions.get(f"{intent['symbol']}:{intent['side']}")
        # A filled Entry remains reserved until a later valid position observation proves it materialized.
        fresh = bool(status.get("source_ok")) and status.get("at", 0) > intent.get("exchange_at", 0)
        if (not alg and executed is not None and executed > 0 and fresh and position
                and position["quality"] == "VALID"
                and number(position["row"]["quantity"]) == executed):
            intent["materialized_lifecycle"] = position["id"]
        if alg:
            child_id = order.get("actualOrderId")
            if exchange_state in {"CANCELED", "EXPIRED", "REJECTED"} and child_id in (None, "", 0, "0"):
                intent["blocking"] = False
            elif child and child.get("status") in TERMINAL and executed is not None and fresh:
                # A terminal child alone never implies that the position is flat.
                if position is None and status.get("last_success") == status.get("at"):
                    intent["blocking"] = False
                elif position and position["id"] == intent["lifecycle"] and position["quality"] == "VALID":
                    expected = number(intent["position_quantity"]) - executed
                    if expected > 0 and number(position["row"]["quantity"]) == expected:
                        intent["blocking"] = False
            elif exchange_state == "NEW":
                # The known open Algo is now protected by the fresh open orders guard.
                intent["blocking"] = True
        elif exchange_state in TERMINAL:
            if ((executed is not None and executed == 0 and exchange_state != "FILLED")
                    or intent.get("materialized_lifecycle") is not None):
                intent["blocking"] = False

    def _prepare(self, kind, symbol, side, amount, price, state, status, positions, previous=None):
        if state["hedge"] is not False or not status.get("source_ok"):
            raise Rejected("Demo requires One-way mode and a complete read")
        if state["exchange_at"] - status.get("at", 0) > 10_000 or status.get("at", 0) > state["exchange_at"]:
            raise Rejected("Position Manager observation does not match the fresh Demo read")
        position = state["position"]
        mark = positive(state["mark"], "Mark")
        payload = dict(symbol=symbol, type=kind, positionSide="BOTH")
        saved = positions.get(f"{symbol}:{side}")
        lifecycle = None
        position_quantity = None
        if kind in ENTRY:
            if (position or any(p["symbol"] == symbol for p in positions.values())
                    or status.get("last_success") != status.get("at")
                    or state["orders"] or state["algo"]):
                raise Rejected("Entry requires a verified flat symbol with no open orders")
            payload["side"] = "BUY" if side == "LONG" else "SELL"
            target = positive(amount, "Notional")
            maximum = number(self.entry_limit()[0])
            if target > maximum:
                raise Rejected("Notional exceeds Demo limit")
            price_ref = mark
            if kind == "LIMIT":
                price_ref = step_value(positive(price, "Limit price"), state["filters"]["PRICE_FILTER"],
                                       "Price", exact=True)
                payload.update(price=format(price_ref, "f"), timeInForce="GTC")
            with localcontext() as context:
                context.prec = 80
                raw = target / price_ref
            lot = state["filters"]["MARKET_LOT_SIZE" if kind == "MARKET" else "LOT_SIZE"]
            if kind == "MARKET" and optional(lot.get("stepSize")) == 0:
                lot = dict(lot, stepSize=state["filters"]["LOT_SIZE"]["stepSize"])
            quantity = step_value(raw, lot, "Qty", exact=False)
            if previous and kind == "MARKET":
                preview_mark = number(previous["preview_mark"])
                drift = abs(mark / preview_mark - 1) * 10000
                if drift > number(previous["drift_bps"]):
                    raise Rejected("Market changed beyond the preview price drift limit")
                quantity = step_value(number(previous["payload"]["quantity"]), lot, "Qty", exact=True)
            notional = quantity * price_ref
            minimum = state["filters"].get("MIN_NOTIONAL", {}).get("notional")
            if minimum is None:
                minimum = state["filters"].get("NOTIONAL", {}).get("minNotional")
            filter_max = optional(state["filters"].get("NOTIONAL", {}).get("maxNotional"))
            if (minimum is None or notional < positive(minimum, "Minimum notional")
                    or notional > maximum or (filter_max is not None and filter_max > 0 and notional > filter_max)):
                raise Rejected("Effective notional violates Demo filters or configured cap")
            perc = state["filters"].get("PERCENT_PRICE")
            if kind == "LIMIT" and perc and not (
                mark * number(perc["multiplierDown"]) <= price_ref <= mark * number(perc["multiplierUp"])
            ):
                raise Rejected("Limit price exceeds configured exchange price band")
            payload["quantity"] = format(quantity, "f")
            history_from = previous["exchange_at"] if previous else max(0, state["exchange_at"] - 60_000)
            history = self.source.trades(symbol, history_from, state["exchange_at"])
            if history is None:
                raise Rejected("Demo Entry history is incomplete")
            if previous and any(t["time"] > previous["exchange_at"] for t in history):
                raise Rejected("Symbol traded after the flat preview")
        else:
            if (not position or not saved or saved["quality"] != "VALID" or position.get("positionSide") != "BOTH"
                    or (number(position["positionAmt"]) > 0) != (side == "LONG")
                    or number(saved["row"]["quantity"]) != abs(number(position["positionAmt"]))):
                raise Rejected("Position lifecycle could not be verified")
            if any(order.get("reduceOnly") not in (True, "true") for order in state["orders"]):
                raise Rejected("Resolve pending Entry orders in Binance Demo before TP/SL")
            counterpart = {"STOP_MARKET", "TAKE_PROFIT_MARKET"}
            for order in state["algo"]:
                kind_on_exchange = order.get("orderType") or order.get("type")
                if (kind_on_exchange not in counterpart or kind_on_exchange == kind
                        or order.get("positionSide") != "BOTH"
                        or order.get("side") != ("SELL" if side == "LONG" else "BUY")
                        or order.get("closePosition") not in (True, "true")):
                    raise Rejected("Conflicting or unverified protective Algo order")
            history = self.source.trades(symbol, status["at"], state["exchange_at"])
            if history is None or any(t["time"] > status["at"] for t in history):
                raise Rejected("Position changed since its latest lifecycle observation")
            trigger = step_value(positive(price, "Trigger"), state["filters"]["PRICE_FILTER"], "Price", exact=True)
            above = (side == "LONG") == (kind == "TAKE_PROFIT_MARKET")
            if trigger == mark or (trigger > mark) != above:
                raise Rejected("Trigger is on the wrong side of current mark")
            payload.update(side="SELL" if side == "LONG" else "BUY", closePosition="true",
                           workingType="MARK_PRICE", triggerPrice=format(trigger, "f"))
            lifecycle = saved["id"]
            position_quantity = format(abs(number(position["positionAmt"])), "f")
            notional = None
        return dict(payload=payload, lifecycle=lifecycle, position_quantity=position_quantity,
                    entry_price=(str(number(position["entryPrice"])) if position else None),
                    notional=str(notional) if notional is not None else None, mark=str(mark),
                    exchange_at=state["exchange_at"])

    def preview(self, kind, symbol, side, amount, price, owner, chat, *, protection=None):
        if symbol not in self.config.symbols or side not in {"LONG", "SHORT"} or kind not in ENTRY | CONDITIONAL:
            raise Rejected("Unsupported symbol, side or order type")
        with self.lock:
            (status, positions), state = self.refresh(), self.source.fresh_state(symbol)
            prepared = self._prepare(kind, symbol, side, amount, price, state, status, positions)
            if protection is not None:
                from .trade_plan import prepare_protection
                protection = prepare_protection(kind, side, price, state, protection)
            with self.store.transaction() as db:
                self._check_blocking(db, symbol, kind, prepared["lifecycle"])
                intent = dict(prepared, id="ath-" + uuid4().hex[:20], kind=kind, symbol=symbol,
                              side=side, owner=owner, chat=chat, amount=amount, price=price,
                              session=self.session, expires=self.clock() + 60,
                              preview_mark=prepared["mark"], drift_bps=self.config.market_drift_bps,
                              state="PENDING_CONFIRMATION", blocking=True)
                if protection is not None:
                    intent["plan"] = dict(prices=protection, state="AWAIT_ENTRY", children={})
                self.store.save(db, intent)
                self.event(db, intent, "PREVIEW")
            return intent

    def _check_blocking(self, db, symbol, kind, lifecycle):
        for other in self.store.leased(db, symbol):
            if other["state"] == "ACCEPTED":
                if (kind in CONDITIONAL and other["kind"] in ENTRY
                        and other.get("materialized_lifecycle") == lifecycle
                        and other.get("exchange_state") in TERMINAL):
                    continue
                if (kind in CONDITIONAL and other["kind"] in CONDITIONAL and other["kind"] != kind
                        and other["lifecycle"] == lifecycle and other.get("exchange_state") == "NEW"):
                    continue
            raise Rejected("Unsettled Demo intent for this symbol; inspect /order first")

    def confirm(self, ident, owner, chat):
        started = self.clock()
        with self.lock:
            with self.store.transaction() as db:
                intent = self._owned(db, ident, owner, chat)
                if intent["state"] != "PENDING_CONFIRMATION":
                    return intent
                if intent["session"] != self.session or self.clock() >= intent["expires"]:
                    return self._invalidate(db, intent, "EXPIRED")
            try:
                (status, positions), state = self.refresh(), self.source.fresh_state(intent["symbol"])
                updated = self._prepare(intent["kind"], intent["symbol"], intent["side"], intent["amount"],
                                        intent["price"], state, status, positions, intent)
                if "plan" in intent:
                    from .trade_plan import prepare_protection
                    prepare_protection(intent["kind"], intent["side"], intent["price"], state, intent["plan"]["prices"])
            except (Rejected, SourceError, KeyError, ValueError, ArithmeticError, TypeError):
                with self.store.transaction() as db:
                    self._invalidate(db, intent, "INVALIDATED")
                raise
            with self.store.transaction() as db:
                try:
                    self._check_blocking(db, intent["symbol"], intent["kind"], intent["lifecycle"])
                except Rejected:
                    return self._invalidate(db, intent, "INVALIDATED")
                if (self.clock() - started > 10 or self.clock() >= intent["expires"]
                        or min(updated["exchange_at"], status.get("at", 0)) <= intent["exchange_at"]
                        or any(updated[k] != intent[k] for k in ("lifecycle", "position_quantity", "entry_price", "payload"))):
                    return self._invalidate(db, intent, "INVALIDATED")
                intent.update(state="SUBMITTING", confirm_mark=updated["mark"],
                              confirm_exchange_at=updated["exchange_at"])
                changed = db.execute("UPDATE demo_intent SET state=?,body=? WHERE id=? AND state=?",
                                     (intent["state"], json.dumps(intent, sort_keys=True), ident,
                                      "PENDING_CONFIRMATION")).rowcount
                if not changed:
                    return self._owned(db, ident, owner, chat)
                self.event(db, intent, "SUBMITTING")
            return self.submit_committed(intent)

    def submit_committed(self, intent):
        try:
            order = self.source.submit(intent["payload"], intent["id"])
            self._exchange_result(intent, order, {}, {})
        except Rejected as exc:
            intent.update(state="REJECTED", blocking=False, reason=str(exc))
        except (UnknownResult, SourceError, KeyError, TypeError, ValueError, ArithmeticError):
            intent["state"] = "UNKNOWN"
        with self.store.transaction() as db:
            self.store.save(db, intent)
            self.event(db, intent, "SUBMIT_RESULT")
        return intent

    def sync_trade_plans(self):
        from .trade_plan import advance
        with self.lock:
            status, positions = self.refresh()
            with self.store.transaction() as db:
                plans = self.store.active_plans(db)
            for intent in plans:
                advance(self, intent, status, positions)
            return status, positions

    def _invalidate(self, db, intent, state):
        intent.update(state=state, blocking=False)
        self.store.save(db, intent)
        self.event(db, intent, state)
        return intent

    def _owned(self, db, ident, owner, chat):
        intent = self.store.get(db, ident)
        if not intent or (intent["owner"], intent["chat"]) != (owner, chat):
            raise Rejected("Unknown intent")
        return intent

    def order(self, ident, owner, chat):
        with self.lock:
            with self.store.transaction() as db:
                intent = self._owned(db, ident, owner, chat)
            if intent["state"] in ACTIVE - {"PENDING_CONFIRMATION"}:
                self.refresh()
            with self.store.transaction() as db:
                return self._owned(db, ident, owner, chat)
