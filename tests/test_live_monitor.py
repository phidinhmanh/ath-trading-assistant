from dataclasses import replace
from decimal import Decimal
import io
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

from ath.live.adapters import BinanceSource, SourceError
from ath.live.alerts import claim, decide, recover_delivery, settle
from ath.live.config import Config
from ath.live.metrics import coverage, evaluate
from ath.live.replay import run
from ath.live.risk import account_findings, finding, position_findings
from ath.live.service import Monitor
from ath.live.store import Store
from ath.live.telegram import position_summary
from ath.live.watchdog import Observer


def row(quantity="2", pnl="10", side="LONG"):
    return dict(symbol="BTCUSDT", side=side, mode="BOTH", quantity=quantity, pnl=pnl, mark="110")


def frame(at=100_000, position=None, fills=None, **other):
    if position is None:
        position = row()
    return dict(dict(at=at, positions={f"BTCUSDT:{position['side']}": position}, orders=[],
                     account={"accountStatus":"NORMAL", "uniMMR":"2"}, cm=False,
                     candles={}, fills={"BTCUSDT": fills} if fills is not None else {}, errors={}), **other)


def fill(at, side, qty):
    return dict(time=at, side=side, qty=qty, positionSide="BOTH")


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.store = Store(root.name)
        self.config = Config(thresholds={"missing_protection":"CRITICAL", "mfe_min":"20",
                                        "unimmr":"1.5", "account_status":{"NORMAL":"NORMAL"}})
        self.monitor = Monitor(self.store, self.config)

    def test_observed_extrema_survive_reconnect_and_sqlite_restart(self):
        config = replace(self.config, thresholds={**self.config.thresholds, "giveback": "0.4"})
        monitor = Monitor(self.store, config)
        for index, pnl in enumerate(("1", "3.3", "2", "1.46")):
            at = 100_000 + index * 30_000
            monitor.apply(frame(at, row(pnl=pnl), fills=[]))
        monitor.mutate_position("adopt", "BTCUSDT", "LONG", 1, 190_000, "20")
        monitor.mutate_position("release", "BTCUSDT", "LONG", 1, 190_000)
        monitor.apply(frame(220_000, positions=None))
        restarted = Monitor(Store(self.store.path.parent), config)
        records = restarted.sync(Mock(collect=Mock(return_value=frame(250_000, row(pnl="1.34"), fills=[]))))
        p = restarted.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual((p["id"], p["segment"], p["mae"], p["mfe"]), (1, 1, "1", "3.3"))
        self.assertEqual((p["segment_started_at"], p["mae_at"], p["mfe_at"]), (100_000, 100_000, 130_000))
        self.assertEqual((p["last_reset_at"], p["reset_reason"]), (100_000, "FIRST_OBSERVATION"))
        self.assertEqual(p["last_observation_at"], 250_000)
        self.assertIn("Giveback: 59.39% (NOT_ARMED)", position_summary(p))
        self.assertIn("Observation Duration: 0:02:30", position_summary(p))
        profit = next(record for record in records if record["kind"] == "Profit")
        self.assertEqual((profit["severity"], profit["reason"]), ("NORMAL", "PROFIT_GIVEBACK_NOT_ARMED"))
        without_minimum = replace(config, thresholds={"giveback": "0.4"})
        self.assertIsNone(position_findings(p, frame(), without_minimum, {})["Profit"]["severity"])

    def test_legacy_rows_keep_extrema_and_do_not_invent_timestamps(self):
        self.monitor.apply(frame(100_000, row(pnl="3.3")))
        with self.store.transaction() as db:
            positions = Store.read(db, "positions")
            old = positions["BTCUSDT:LONG"]
            for field in ("segment_started_at", "mae_at", "mfe_at", "last_observation_at",
                          "last_reset_at", "reset_reason"):
                del old[field]
            Store.write(db, "positions", positions)
        self.monitor.apply(frame(130_000, row(pnl="1.34"), fills=[]))
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual((p["mfe"], p["mae"], p["mae_at"]), ("3.3", "1.34", 130_000))
        self.assertIn("MFE At: N/A", position_summary(p))
        self.assertIn("Reset Reason: N/A", position_summary(p))

    def test_tc_v02_01_reopen_between_polls_and_missing_history(self):
        self.monitor.apply(frame())
        old = self.monitor.mutate_position("adopt", "BTCUSDT", "LONG", 1, 100_000, "30")
        self.monitor.apply(frame(130_000, fills=[fill(110_000,"SELL","2"), fill(115_000,"BUY","2")]))
        current = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertNotEqual(current["id"], old["id"])
        self.assertEqual(current["opened"], 115_000)
        self.assertFalse(current["adopted"])
        with self.store.transaction() as db:
            self.assertEqual(Store.read(db, "archive:1")["risk"], "3E+1")
        self.monitor.apply(frame(160_000))
        with self.assertRaisesRegex(ValueError, "đối soát"):
            self.monitor.mutate_position("adopt", "BTCUSDT", "LONG", 1, 160_000)

    def test_tc_v02_02_quantity_change_clears_baseline_and_keeps_old_audit(self):
        self.monitor.apply(frame())
        p = self.monitor.mutate_position("adopt", "BTCUSDT", "LONG", 1, 100_000, "20")
        self.assertEqual(evaluate(p, frame(), self.config)["r"], Decimal(".5"))
        self.assertEqual(evaluate(p, frame(), self.config)["giveback_state"], "NOT_ARMED")
        self.monitor.apply(frame(130_000, row("3", "5"), fills=[fill(120_000,"BUY","1")]))
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual((p["segment"], p["risk"], p["mfe"], p["lifetime_mfe"]), (2, None, "5", "10"))
        self.assertEqual((p["reset_reason"], p["last_reset_at"]), ("QUANTITY_CHANGED", 130_000))
        self.monitor.mutate_position("risk", "BTCUSDT", "LONG", 1, 130_000, "3")
        self.assertEqual(self.monitor.read_status()[1]["BTCUSDT:LONG"]["segment"], 2)

    def test_tc_v02_03_coverage_independent_of_trigger_price_basis(self):
        self.monitor.apply(frame())
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        orders = [dict(symbol="BTCUSDT", side="SELL", mode="BOTH", type="STOP_MARKET",
                       safe=True, whole=False, remaining="2", working="CONTRACT_PRICE", trigger="100")]
        candles = [[i * 60000, "111", "109", "110"] for i in range(30)]
        snap = frame(1_800_000, orders=orders, candles={"BTCUSDT":candles})
        self.assertEqual(evaluate(p, snap, self.config)["coverage"], "FULL")
        self.assertIsNone(evaluate(p, snap, self.config)["atr_distance"])
        orders[0]["working"] = "MARK_PRICE"
        self.assertEqual(evaluate(p, snap, self.config)["atr_distance"], 5)
        self.assertIsNone(evaluate(p, snap, self.config)["ewma"])
        self.assertEqual(coverage(row(), orders * 2)[0], "UNKNOWN")

    def test_tc_v02_04_cm_visible_and_partial_row_failure_is_local(self):
        rows, bad, complete = BinanceSource.parse_positions([
            dict(symbol="ETHUSDT", positionSide="LONG", positionAmt="invalid"),
            dict(symbol="BTCUSDT", positionSide="BOTH", positionAmt="2", unRealizedProfit="5"),
        ])
        self.assertTrue(complete)
        self.assertEqual(bad, ["ETHUSDT:LONG"])
        records = self.monitor.apply(frame(positions=rows, bad_positions=bad, cm=True))
        self.assertEqual(self.monitor.read_status()[1]["BTCUSDT:LONG"]["quality"], "VALID")
        self.assertIn("CM_NOT_MONITORED", {r["reason"] for r in records})

    def test_tc_v02_05_release_keeps_protection_and_ack_does_not_clear_risk(self):
        records = self.monitor.apply(frame())
        alert = next(r for r in records if r["reason"] == "PROTECTION_NONE")
        self.monitor.mutate_position("adopt", "BTCUSDT", "LONG", 1, 100_000)
        self.monitor.mutate_position("release", "BTCUSDT", "LONG", 1, 100_000)
        self.assertEqual(self.monitor.ack(alert["id"], 1, 100_000), "ACKNOWLEDGED")
        new = self.monitor.apply(frame(130_000, fills=[]))
        self.assertTrue(any(r["reason"] == "PROTECTION_NONE" and r["severity"] == "CRITICAL" for r in new))

    def test_tc_v02_06_unimmr_requires_verified_ratio_and_lower_is_worse(self):
        event = frame(account={"uniMMR":"1.2", "accountStatus":"NORMAL"})
        self.assertEqual(account_findings(event, self.config)["Account"]["severity"], "NORMAL")
        verified = replace(self.config, unimmr_verified=True)
        self.assertEqual(account_findings(event, verified)["Account"]["severity"], "WARNING")
        self.assertEqual(account_findings(frame(), verified)["Account"]["severity"], "NORMAL")

    def test_budget_obeys_retry_after_without_requesting_again(self):
        clock = Mock(return_value=100)
        reader = Mock()
        reader._open.side_effect = HTTPError("https://example.test", 418, "", {"Retry-After":"60"}, io.BytesIO())
        source = BinanceSource(reader, self.config, clock=clock)
        for _ in range(2):
            with self.assertRaisesRegex(SourceError, "BINANCE_IP_BANNED"):
                source.read("https://example.test", "/test", {}, 1)
        reader._open.assert_called_once()

    def test_critical_bypasses_sleep_and_outbox_restart_retains_uncertainty(self):
        config = replace(self.config, notify=True, zone="UTC", sleep_start=0, sleep_end=300,
                         attempts={"CRITICAL":3}, cooldown={"CRITICAL":900})
        with self.store.transaction() as db:
            warn = decide(db, "ACCOUNT", "Monitoring", finding("WARNING","WARN"), 1000, config)
            critical = decide(db, "ACCOUNT", "Monitoring", finding("CRITICAL","FAIL"), 2000, config)
        self.assertEqual(warn["delivery"], "SLEEP_DEFERRED")
        self.assertEqual(critical["delivery"], "QUEUED")
        rows = claim(self.store, config, 2000)
        self.assertEqual(len(rows), 1)
        recover_delivery(self.store, 3000, False)
        second = claim(self.store, config, 3000)
        self.assertEqual(second[0]["id"], rows[0]["id"])
        self.assertEqual(second[0]["status"], "UNKNOWN")
        settle(self.store, second, 3000, code=429, retry_after=10)
        self.assertEqual(claim(self.store, config, 12_999), [])
        final = claim(self.store, config, 13_000)
        settle(self.store, final, 13_000, code=403)
        self.assertEqual(claim(self.store, config, 60_000), [])

    def test_watchdog_monotonic_stale_and_new_session(self):
        clock = Mock(return_value=100)
        observer = Observer(30, clock=clock)
        self.assertIsNone(observer.check(dict(boot="A", session="old", counter=1, monotonic=100)))
        clock.return_value = 130
        self.assertEqual(observer.check(None), "HEARTBEAT_LOST")
        self.assertIsNone(observer.check(None))
        self.assertEqual(observer.check(dict(boot="A", session="new", counter=1, monotonic=130)),
                         "HEARTBEAT_RECOVERED")

    def test_replay_is_deterministic_and_scores_critical(self):
        fixture = dict(schema=1, config_version=self.config.version, snapshots=[frame(), frame(130_000, fills=[])],
                       labels=[dict(severity="CRITICAL", scope="BTCUSDT:LONG:1", kind="Protection",
                                    at=105_000, window_start=90_000, window_end=120_000)])
        first = run(fixture, self.config)
        self.assertEqual(first, run(fixture, self.config))
        self.assertEqual(first["metrics"]["critical_recall"], 1)
        self.assertEqual(first["metrics"]["alert_lead_time_ms"], [5000])

    def test_market_fast_path_filters_favorable_move_and_recovers_with_hysteresis(self):
        self.monitor.apply(frame())
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        config = replace(self.config, thresholds={
            "fast_adverse_return":"0.03", "adverse_return":"0.01", "market_ratio":"1.1",
        })
        def candles(last):
            return [[i * 60_000, str(value + 1), str(value - 1), str(value)]
                    for i, value in enumerate([100] * 29 + [last])]
        up = frame(1_800_000, candles={"BTCUSDT":candles(108)})
        down = frame(1_800_000, candles={"BTCUSDT":candles(92)})
        self.assertGreater(evaluate(p, up, config)["ewma"], Decimal("1.1"))
        self.assertEqual(position_findings(p, up, config, {})["Market"]["severity"], "NORMAL")
        self.assertEqual(position_findings(p, down, config, {})["Market"]["reason"], "ADVERSE_MOVE_FAST")

    def test_parallel_ordinary_alerts_group_and_ack_old_id_does_not_ack_new(self):
        config = replace(self.config, notify=True, group_seconds=2)
        with self.store.transaction() as db:
            a = decide(db, "BTCUSDT:LONG:1", "Loss", finding("WARNING", "A"), 1000, config)
            decide(db, "ETHUSDT:LONG:2", "Loss", finding("WARNING", "B"), 1000, config)
        self.assertFalse(claim(self.store, config, 2999))
        grouped = claim(self.store, config, 3000)
        self.assertEqual(len(grouped), 2)
        settle(self.store, grouped, 3000, receipt="delivery-id")
        with self.store.transaction() as db:
            active = decide(db, "BTCUSDT:LONG:1", "Loss", finding("CRITICAL", "C"), 4000, config)
        self.assertEqual(self.monitor.ack(a["id"], 1, 4001), "SUPERSEDED: " + active["id"])
        with self.store.transaction() as db:
            alert = Store.read(db, "alert:BTCUSDT:LONG:1:Loss")
        self.assertFalse(alert["acked"])
