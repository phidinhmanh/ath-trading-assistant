from decimal import localcontext
from fractions import Fraction
import json
import sqlite3
from uuid import uuid4

from .config import positive


class OrderManager:
    def __init__(self, config, store, exchange):
        self.config = config
        self.store = store
        self.exchange = exchange
        self.ready = False

    def reconcile(self):
        self.ready = False
        for intent in self.store.pending():
            result = self.exchange.lookup(intent["client_id"])
            status = "ACCEPTED" if result == "ACCEPTED" else "UNKNOWN"
            if status != intent["status"]:
                self.store.record(intent["key"], status)
        self.ready = not self.store.pending()

    def market(self, key, symbol, side, amount):
        with localcontext() as context:
            context.prec = 80
            notional = positive(amount)
            payload = json.dumps([symbol, side, str(notional.normalize())])
            previous = self.store.get(key)
            if previous is not None:
                if previous["payload"] != payload:
                    raise ValueError("Update ID already used for a different intent")
                return self.response(previous)
            if not self.ready:
                raise ValueError("Execution blocked pending reconciliation")
            market = self.config.markets.get(symbol)
            if market is None or side not in {"BUY", "SELL"}:
                raise ValueError("Symbol or side rejected")
            if notional > self.config.max_notional:
                raise ValueError("Notional exceeds configured limit")
            steps = Fraction(notional) // (Fraction(market.price) * Fraction(market.step))
            quantity = steps * market.step
            if (quantity < market.min_quantity or quantity * market.price < market.min_notional
                    or quantity * market.price > notional):
                raise ValueError("Quantity or effective notional rejected by filters")
        client_id = uuid4().hex
        try:
            self.store.record(key, "SUBMITTING", payload=payload,
                              client_id=client_id, quantity=str(quantity))
            try:
                result = self.exchange.submit_market(client_id, symbol, side, quantity)
            except TimeoutError:
                self.ready = False
                self.store.record(key, "UNKNOWN")
                self.reconcile()
            else:
                if result != "ACCEPTED":
                    self.ready = False
                self.store.record(key, "ACCEPTED" if result == "ACCEPTED" else "UNKNOWN")
        except sqlite3.Error:
            self.ready = False
            raise
        return self.response(self.store.get(key))

    @staticmethod
    def response(row):
        return {field: row[field] for field in ("client_id", "quantity", "status")}
