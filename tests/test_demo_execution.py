from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from ath.demo.adapter import DEMO_HOST, DemoSource, Rejected, UnknownResult
from ath.demo.config import DemoConfig
from ath.demo.execution import Execution, IntentStore
from ath.live.adapters import BinanceSource, SourceError
from ath.live.config import Config

RULES = {
    "LOT_SIZE": {"minQty": ".001", "maxQty": "10", "stepSize": ".001"},
    "MARKET_LOT_SIZE": {"minQty": ".001", "maxQty": "10", "stepSize": ".001"},
    "PRICE_FILTER": {"minPrice": "1", "maxPrice": "1000000", "tickSize": ".1"},
    "MIN_NOTIONAL": {"notional": "5"},
}


class FakeExchange:
    def __init__(self):
        self.snapshot = dict(hedge=False, position=None, mark="50000",
                             orders=[], algo=[], filters=RULES)
        self.time = 100000
        self.posts = []
        self.book = {}
        self.timeout = False
        self.history = []
        self.lookups_unavailable = False

    def fresh_state(self, symbol):
        self.time += 20
        return dict(deepcopy(self.snapshot), exchange_at=self.time)

    def trades(self, symbol, start, end):
        return self.history

    def submit(self, payload, ident):
        self.posts.append((payload, ident))
        order = {"symbol": payload["symbol"]}
        if "triggerPrice" in payload:
            order.update(algoId=2, clientAlgoId=ident, algoStatus="NEW")
        else:
            order.update(orderId=1, clientOrderId=ident, status="FILLED", executedQty=payload["quantity"])
        self.book[ident] = order
        if self.timeout:
            raise UnknownResult("after send")
        return order

    def lookup(self, intent):
        if self.lookups_unavailable or intent["id"] not in self.book:
            raise SourceError("not found")
        return self.book[intent["id"]]


class FakeMonitor:
    def __init__(self, source):
        self.source = source
        self.positions = {}
        self.timestamp = 0

    def sync(self, source):
        source.time += 20
        self.timestamp = source.time

    def read_status(self):
        return dict(source_ok=True, at=self.timestamp, last_success=self.timestamp), self.positions


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = IntentStore(folder.name, "demo-test")
        self.source = FakeExchange()
        self.monitor = FakeMonitor(self.source)
        self.config = DemoConfig(frozenset({"BTCUSDT"}), "500", "25", 10, 20)
        self.clock = Mock(return_value=10)
        self.execution = Execution(self.store, self.source, self.monitor, self.config, clock=self.clock)

    def preview(self, kind="MARKET", price=None, amount="100"):
        return self.execution.preview(kind, "BTCUSDT", "LONG", amount, price, 1, 1)

    def put_position(self, ident=1, quality="VALID"):
        self.source.snapshot["position"] = dict(positionSide="BOTH", positionAmt=".002", entryPrice="49000")
        self.monitor.positions = {"BTCUSDT:LONG": dict(id=ident, quality=quality, symbol="BTCUSDT",
                                                       row=dict(quantity=".002"))}

    def test_market_quantity_fixed_and_duplicate_confirms_only_send_once(self):
        intent = self.preview()
        self.source.snapshot["mark"] = "50100"
        with ThreadPoolExecutor(max_workers=2) as pool:
            outputs = list(pool.map(lambda _: self.execution.confirm(intent["id"], 1, 1), range(2)))
        self.assertTrue(all(i["state"] == "ACCEPTED" for i in outputs))
        self.assertEqual(len(self.source.posts), 1)
        self.assertEqual(self.source.posts[0][0]["quantity"], "0.002")
        self.assertEqual(outputs[0]["confirm_mark"], "50100")
        with self.assertRaisesRegex(Rejected, "Unsettled"):
            self.preview()

    def test_configured_limit_persists_and_revalidates_pending_intent(self):
        self.assertEqual(self.execution.entry_limit(), ("500", "startup"))
        self.execution.set_entry_limit("10000", 1, 1)
        intent = self.preview(amount="10000")
        self.execution.set_entry_limit("100", 1, 1)
        with self.assertRaisesRegex(Rejected, "Notional exceeds"):
            self.execution.confirm(intent["id"], 1, 1)
        self.assertFalse(self.source.posts)
        self.assertEqual(self.execution.order(intent["id"], 1, 1)["state"], "INVALIDATED")
        restarted = Execution(IntentStore(self.store.path.parent, "demo-test"),
                              self.source, self.monitor, self.config)
        self.assertEqual(restarted.entry_limit(), ("100", "telegram"))
        with self.assertRaises(Rejected):
            restarted.set_entry_limit("NaN", 1, 1)
        self.assertEqual(restarted.entry_limit(), ("100", "telegram"))
        self.assertEqual(restarted.set_entry_limit(None, 1, 1), ("500", "startup"))
        with self.store.transaction() as db:
            changes = [json.loads(row["body"]) for row in db.execute("SELECT body FROM decisions ORDER BY id")]
        self.assertEqual([r["value"] for r in changes if r["action"] == "DEMO_MAX_NOTIONAL_UPDATED"],
                         ["10000", "100", "500"])

    def test_market_drift_wrong_owner_and_ttl_never_send(self):
        intent = self.preview()
        with self.assertRaisesRegex(Rejected, "Unknown intent"):
            self.execution.confirm(intent["id"], 2, 1)
        self.source.snapshot["mark"] = "50500"
        with self.assertRaisesRegex(Rejected, "drift"):
            self.execution.confirm(intent["id"], 1, 1)
        self.assertEqual(self.execution.confirm(intent["id"], 1, 1)["state"], "INVALIDATED")
        new = self.preview()
        self.clock.return_value = 70
        self.assertEqual(self.execution.confirm(new["id"], 1, 1)["state"], "EXPIRED")
        self.assertEqual(self.source.posts, [])

    def test_limit_filters_and_unseen_trade_between_flat_snapshots(self):
        with self.assertRaisesRegex(Rejected, "filters"):
            self.preview("LIMIT", "50000.01")
        intent = self.preview("LIMIT", "50000")
        self.assertEqual(intent["payload"]["timeInForce"], "GTC")
        self.source.history = [{"time": intent["exchange_at"] + 1}]
        with self.assertRaisesRegex(Rejected, "traded after"):
            self.execution.confirm(intent["id"], 1, 1)
        self.assertEqual(self.source.posts, [])

    def test_protection_uses_lifecycle_rejects_pending_entry_and_wrong_trigger(self):
        self.put_position()
        with self.assertRaisesRegex(Rejected, "wrong side"):
            self.preview("STOP_MARKET", "51000", None)
        self.source.snapshot["orders"] = [{"reduceOnly": False}]
        with self.assertRaisesRegex(Rejected, "pending Entry"):
            self.preview("STOP_MARKET", "49000", None)
        self.source.snapshot["orders"] = []
        stop = self.preview("STOP_MARKET", "48000", None)
        self.assertEqual(stop["lifecycle"], 1)
        self.put_position(2)
        self.assertEqual(self.execution.confirm(stop["id"], 1, 1)["state"], "INVALIDATED")
        self.put_position(quality="UNRESOLVED")
        with self.assertRaisesRegex(Rejected, "lifecycle"):
            self.preview("TAKE_PROFIT_MARKET", "51000", None)
        self.assertEqual(self.source.posts, [])

    def test_algo_trigger_and_child_fill_do_not_imply_flat(self):
        self.put_position()
        intent = self.preview("TAKE_PROFIT_MARKET", "51000", None)
        sent = self.execution.confirm(intent["id"], 1, 1)
        self.assertEqual(sent["exchange_state"], "NEW")
        self.assertEqual(sent["payload"]["closePosition"], "true")
        self.assertNotIn("quantity", sent["payload"])
        self.source.book[intent["id"]].update(algoStatus="FINISHED", actualOrderId="5",
            child=dict(symbol="BTCUSDT", orderId=5, status="FILLED", executedQty=".002"))
        self.assertTrue(self.execution.order(intent["id"], 1, 1)["blocking"])
        self.source.snapshot["position"] = None
        self.monitor.positions = {}
        observed = self.execution.order(intent["id"], 1, 1)
        self.assertFalse(observed["blocking"])
        self.assertEqual(observed["child_state"], "FILLED")

    def test_timeout_and_restart_reconcile_but_never_resubmit(self):
        self.source.timeout = True
        intent = self.preview()
        self.assertEqual(self.execution.confirm(intent["id"], 1, 1)["state"], "UNKNOWN")
        self.source.lookups_unavailable = True
        restarted = Execution(self.store, self.source, self.monitor, self.config, clock=self.clock)
        self.assertEqual(restarted.order(intent["id"], 1, 1)["state"], "UNKNOWN")
        self.assertEqual(restarted.confirm(intent["id"], 1, 1)["state"], "UNKNOWN")
        self.source.lookups_unavailable = False
        self.put_position()
        settled = restarted.order(intent["id"], 1, 1)
        self.assertEqual((settled["state"], settled["materialized_lifecycle"]), ("ACCEPTED", 1))
        self.assertFalse(settled["blocking"])
        self.assertEqual(len(self.source.posts), 1)

    def test_bad_hedge_mode_and_sqlite_audit_failure_prevent_send(self):
        self.source.snapshot["hedge"] = True
        with self.assertRaisesRegex(Rejected, "One-way"):
            self.preview()
        self.source.snapshot["hedge"] = False
        intent = self.preview()
        import sqlite3
        with self.store.transaction() as db:
            db.execute("CREATE TRIGGER fail_audit BEFORE INSERT ON decisions BEGIN SELECT RAISE(ABORT, 'test'); END")
        with self.assertRaises(sqlite3.Error):
            self.execution.confirm(intent["id"], 1, 1)
        self.assertEqual(self.source.posts, [])


class Response(io.BytesIO):
    headers = {}

    def __init__(self, data):
        super().__init__(json.dumps(data).encode())


class RouteTests(unittest.TestCase):
    def test_demo_writes_pinned_and_routes_are_separate(self):
        replies = [
            Response(dict(serverTime=123456)),
            Response(dict(symbol="BTCUSDT", clientOrderId="n", orderId=1, status="NEW")),
            Response(dict(symbol="BTCUSDT", clientAlgoId="s", algoId=2, algoStatus="NEW")),
        ]
        transport = Mock(side_effect=replies)
        config = DemoConfig(frozenset({"BTCUSDT"}), "500", "25", 2, 4)
        source = DemoSource("demo-key", "demo-secret", Config(), config, transport=transport)
        source.submit(dict(type="LIMIT", symbol="BTCUSDT", quantity="0.01"), "n")
        source.submit(dict(type="STOP_MARKET", symbol="BTCUSDT", triggerPrice="40000",
                           closePosition="true"), "s")
        requests = [c.args[0] for c in transport.call_args_list]
        self.assertEqual([urlsplit(r.full_url).path for r in requests],
                         ["/fapi/v1/time", "/fapi/v1/order", "/fapi/v1/algoOrder"])
        self.assertTrue(all(r.full_url.startswith(DEMO_HOST + "/") for r in requests))
        self.assertEqual(parse_qs(requests[2].data.decode())["algoType"], ["CONDITIONAL"])
        self.assertNotIn("quantity", parse_qs(requests[2].data.decode()))
        with self.assertRaisesRegex(Rejected, "Invalid regular"):
            source.submit(dict(type="LIMIT", triggerPrice="1", quantity="1"), "bad")
        with self.assertRaisesRegex(Rejected, "rate limit"):
            source.submit(dict(type="MARKET", quantity="1"), "rate")
        self.assertEqual(transport.call_count, 3)

    def test_collect_reads_exact_pm_and_demo_algo_paths(self):
        row = dict(symbol="BTCUSDT", positionAmt="1", positionSide="BOTH", unRealizedProfit="1")
        for cls, expected_host, expected_path in (
            (BinanceSource, "papi.binance.com", "/papi/v1/um/algo/openAlgoOrders"),
            (DemoSource, "demo-fapi.binance.com", "/fapi/v1/openAlgoOrders"),
        ):
            urls = []
            def open_url(request, **kwargs):
                url = urlsplit(request.full_url)
                urls.append((url.netloc, url.path))
                if url.path.endswith("/time"):
                    return Response(dict(serverTime=160000))
                if url.path.endswith("/positionRisk") and "/cm/" not in url.path:
                    return Response([row])
                if url.path.endswith("/account"):
                    return Response({})
                return Response([])
            if cls is BinanceSource:
                reader = Mock(_open=open_url, _key="fixture-key", _secret="fixture-secret")
                source = cls(reader, Config())
            else:
                source = cls("fixture-key", "fixture-secret", Config(),
                             DemoConfig(frozenset({"BTCUSDT"}), "500", "20", 10, 20),
                             transport=open_url)
            snapshot = source.collect({})
            self.assertIn((expected_host, expected_path), urls)
            self.assertEqual(snapshot["orders"], [])
