from tempfile import TemporaryDirectory
import unittest

from ath.demo.adapter import Rejected, UnknownResult
from ath.demo.config import DemoConfig
from ath.demo.execution import Execution, IntentStore
from test_demo_execution import FakeExchange, FakeMonitor


class PlanExchange(FakeExchange):
    def __init__(self):
        super().__init__()
        self.lose_sl_reply = False
        self.reject_sl = False

    def check_order_budget(self):
        pass

    def submit(self, payload, ident):
        if "closePosition" not in payload:
            if payload["type"] == "LIMIT":
                self.posts.append((payload, ident))
                self.book[ident] = dict(symbol=payload["symbol"], clientOrderId=ident, orderId=1,
                                        status="NEW", executedQty="0")
                return self.book[ident]
            return super().submit(payload, ident)
        self.posts.append((payload, ident))
        is_sl = payload["type"] == "STOP_MARKET"
        if is_sl and self.reject_sl:
            raise Rejected("SL rejected by fixture")
        result = dict(payload, algoId=10 + len(self.posts), clientAlgoId=ident, algoStatus="NEW")
        self.book[ident] = result
        self.snapshot["algo"].append(result)
        if is_sl and self.lose_sl_reply:
            raise UnknownResult("SL accepted but response was lost")
        return result


class TradePlanTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = IntentStore(tmp.name, "demo-test")
        self.source = PlanExchange()
        self.monitor = FakeMonitor(self.source)
        self.config = DemoConfig(frozenset({"BTCUSDT"}), "500", "25", 10, 20)
        self.execution = Execution(self.store, self.source, self.monitor, self.config)

    def confirm_plan(self, kind="MARKET"):
        intent = self.execution.preview(kind, "BTCUSDT", "LONG", "100",
                                        "49900" if kind == "LIMIT" else None,
                                        1, 1, protection={"SL":"49000","TP":"51000"})
        self.assertEqual(self.source.posts, [])
        intent = self.execution.confirm(intent["id"], 1, 1)
        self.assertEqual(len(self.source.posts), 1)
        return intent

    def observe_fill(self, intent, quantity, state):
        self.source.book[intent["id"]].update(status=state, executedQty=quantity)
        self.source.snapshot["position"] = dict(positionSide="BOTH", positionAmt=quantity, entryPrice="50000")
        self.monitor.positions = {"BTCUSDT:LONG": dict(id=9, quality="VALID", symbol="BTCUSDT",
                                                       row=dict(quantity=quantity))}
        self.source.history = [dict(time=intent["confirm_exchange_at"] + 1, id=13, orderId=1,
                                    side="BUY", qty=quantity, positionSide="BOTH")]

    def stored(self, intent):
        with self.store.transaction() as db:
            return self.store.get(db, intent["id"])["plan"]

    def test_market_verifies_stop_then_tp_and_recovers_lost_reply(self):
        intent = self.confirm_plan()
        self.observe_fill(intent, ".002", "FILLED")
        self.source.lose_sl_reply = True
        self.execution.sync_trade_plans()
        self.assertEqual([p["type"] for p, _ in self.source.posts], ["MARKET", "STOP_MARKET"])
        self.assertEqual(self.stored(intent)["state"], "AWAIT_SL")
        self.execution = Execution(IntentStore(self.store.path.parent, "demo-test"),
                                   self.source, self.monitor, self.config)
        self.execution.sync_trade_plans()
        self.assertEqual([p["type"] for p, _ in self.source.posts],
                         ["MARKET", "STOP_MARKET", "TAKE_PROFIT_MARKET"])
        self.assertEqual(self.stored(intent)["state"], "AWAIT_TP")
        self.execution.sync_trade_plans()
        self.execution.sync_trade_plans()
        self.assertEqual(self.stored(intent)["state"], "VERIFIED")
        self.assertEqual(len(self.source.posts), 3)

    def test_limit_partial_waits_then_protects_actual_final_quantity(self):
        intent = self.confirm_plan("LIMIT")
        self.observe_fill(intent, ".001", "PARTIALLY_FILLED")
        self.source.snapshot["orders"] = [{"reduceOnly": False}]
        self.execution.sync_trade_plans()
        self.assertEqual(self.stored(intent)["state"], "PARTIAL_ENTRY")
        self.assertEqual(len(self.source.posts), 1)
        self.source.snapshot["orders"] = []
        self.source.book[intent["id"]]["status"] = "CANCELED"
        self.execution.sync_trade_plans()
        self.assertEqual([p["type"] for p, _ in self.source.posts], ["LIMIT", "STOP_MARKET"])
        with self.store.transaction() as db:
            child = self.store.get(db, self.stored_id(db, intent, "SL"))
            self.assertEqual(child["position_quantity"], "0.001")
            self.assertEqual(child["lifecycle"], 9)

    def stored_id(self, db, intent, leg):
        return self.store.get(db, intent["id"])["plan"]["children"][leg]

    def test_sl_rejection_stops_tp_and_enqueues_critical_once(self):
        intent = self.confirm_plan()
        self.observe_fill(intent, ".002", "FILLED")
        self.source.reject_sl = True
        self.execution.sync_trade_plans()
        self.execution.sync_trade_plans()
        self.assertEqual(self.stored(intent)["state"], "FAILED")
        self.assertEqual([p["type"] for p, _ in self.source.posts], ["MARKET", "STOP_MARKET"])
        with self.store.transaction() as db:
            alerts = db.execute("SELECT severity,body FROM outbox").fetchall()
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["severity"], "CRITICAL")
        self.assertIn("/order " + intent["id"], alerts[0]["body"])

    def test_same_quantity_from_another_order_does_not_authorize_protection(self):
        intent = self.confirm_plan()
        self.observe_fill(intent, ".002", "FILLED")
        self.source.history[0]["orderId"] = 12345
        self.execution.sync_trade_plans()
        self.assertEqual(self.stored(intent)["state"], "FAILED")
        self.assertEqual(len(self.source.posts), 1)

