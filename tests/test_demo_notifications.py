"""Acceptance cases for the shipped Demo notification policy; no real sends."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import bot
from ath.live.alerts import claim, settle
from ath.live.config import Config
from ath.live.positions import new_position
from ath.live.replay import run
from ath.live.risk import position_findings
from ath.live.service import Monitor
from ath.live.store import Store

POLICY = Path(__file__).resolve().parents[1] / "config" / "monitor-demo.json"


def snapshot(at=100000, pnl="10", orders=None, candles=None, side="LONG"):
    row = dict(symbol="BTCUSDT", side=side, mode="BOTH", quantity="2", pnl=pnl, mark="110")
    return dict(at=at, positions={f"BTCUSDT:{side}": row}, orders=orders or [],
                account={}, cm=False, candles=candles or {}, fills={"BTCUSDT": []}, errors={})


def stop(quantity="2", trigger="100"):
    return dict(symbol="BTCUSDT", side="SELL", mode="BOTH", type="STOP_MARKET",
                safe=True, whole=False, remaining=quantity, working="MARK_PRICE", trigger=trigger)


class DemoNotificationTests(unittest.TestCase):
    def setUp(self):
        self.config = Config.load(POLICY)
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.monitor = Monitor(Store(root.name), self.config)

    def test_profile_is_demo_only_and_has_complete_delivery_policy(self):
        self.assertTrue(self.config.notify)
        self.assertEqual(self.config.environment, "demo")
        self.assertFalse(self.config.unimmr_verified)
        with self.assertRaisesRegex(ValueError, "other environment"):
            bot.create_read_monitor("live", self.monitor.store.path.parent, POLICY, 123)

    def test_missing_sl_is_immediate_critical_and_partial_is_grouped_warning(self):
        records = self.monitor.apply(snapshot())
        missing = next(r for r in records if r["kind"] == "Protection")
        self.assertEqual((missing["severity"], missing["delivery"], missing["path"]),
                         ("CRITICAL", "QUEUED", "FAST"))
        rows = claim(self.monitor.store, self.config, 100000)
        self.assertTrue(any("Chưa có Stop Loss" in row["body"] for row in rows))
        settle(self.monitor.store, rows, 100000, receipt="simulated-send")
        records = self.monitor.apply(snapshot(160000, orders=[stop("1")]))
        partial = next(r for r in records if r["kind"] == "Protection")
        self.assertEqual((partial["severity"], partial["delivery"]), ("WARNING", "QUEUED"))
        self.assertEqual(claim(self.monitor.store, self.config, 169999), [])
        self.assertTrue(claim(self.monitor.store, self.config, 170000))

    def test_loss_half_r_is_queued_from_real_monitor(self):
        self.monitor.apply(snapshot(orders=[stop()]))
        self.monitor.mutate_position("adopt", "BTCUSDT", "LONG", 123, 100000, "20")
        records = self.monitor.apply(snapshot(130000, pnl="-10", orders=[stop()]))
        loss = next(r for r in records if r["kind"] == "Loss")
        self.assertEqual((loss["severity"], loss["delivery"]), ("WARNING", "QUEUED"))
        self.assertEqual(loss["values"]["value"], "-0.5")

    def test_giveback_arms_at_ten_and_ignores_small_pnl(self):
        self.monitor.apply(snapshot(pnl="15", orders=[stop()]))
        records = self.monitor.apply(snapshot(130000, pnl="9", orders=[stop()]))
        profit = next(r for r in records if r["kind"] == "Profit")
        self.assertEqual((profit["severity"], profit["delivery"]), ("WARNING", "QUEUED"))
        self.assertEqual(profit["values"]["value"], "0.4")
        with self.monitor.store.transaction() as db:
            body = db.execute("SELECT body FROM outbox WHERE id=?", (profit["queue_id"],)).fetchone()["body"]
        self.assertIn("Cảnh báo · BTCUSDT LONG", body)
        self.assertIn("đã giảm 40.0% từ đỉnh quan sát", body)
        self.assertNotIn("PROFIT_THRESHOLD", body)
        snap = snapshot(pnl="0.01", orders=[stop()])
        position = new_position(next(iter(snap["positions"].values())), 100000, 1)
        position["row"]["pnl"] = "-1"
        finding = position_findings(position, snap, self.config, {})["Profit"]
        self.assertEqual(finding["reason"], "PROFIT_GIVEBACK_NOT_ARMED")

    def test_verified_sl_recovery_is_clear_and_does_not_request_ack(self):
        self.monitor.apply(snapshot(orders=[]))
        records = self.monitor.apply(snapshot(130000, orders=[stop()]))
        event = next(r for r in records if r["kind"] == "Protection")
        self.assertEqual((event["reason"], event["action"]), ("PROTECTION_FULL", "RECOVERY"))
        with self.monitor.store.transaction() as db:
            body = db.execute("SELECT body FROM outbox WHERE id=?", (event["queue_id"],)).fetchone()["body"]
        self.assertIn("Đã phục hồi · BTCUSDT LONG", body)
        self.assertIn("Stop Loss bảo vệ toàn bộ", body)
        self.assertNotIn("/ack", body)

    def test_atr_distance_and_directional_fast_path_long_short(self):
        def candles(last):
            return [[i * 60000, str(v + 1), str(v - 1), str(v)]
                    for i, v in enumerate([100] * 29 + [last])]
        for side, last, critical in (("LONG", 108, False), ("LONG", 92, True),
                                     ("SHORT", 108, True), ("SHORT", 92, False)):
            snap = snapshot(1800000, orders=[stop()], candles={"BTCUSDT": candles(last)}, side=side)
            position = new_position(next(iter(snap["positions"].values())), 1800000, 1)
            market = position_findings(position, snap, self.config, {})["Market"]
            self.assertEqual(market["severity"] == "CRITICAL", critical)
        snap = snapshot(1800000, orders=[stop(trigger="109")], candles={"BTCUSDT": candles(100)})
        position = new_position(next(iter(snap["positions"].values())), 1800000, 1)
        self.assertEqual(position_findings(position, snap, self.config, {})["Stop"]["severity"], "WARNING")

    def test_critical_repeats_after_restart_and_ack_even_during_sleep(self):
        config = replace(self.config, zone="UTC", sleep_start=0, sleep_end=300)
        self.monitor.config = config
        first = self.monitor.apply(snapshot())
        event = next(r for r in first if r["kind"] == "Protection")
        rows = claim(self.monitor.store, config, 100000)
        settle(self.monitor.store, rows, 100000, receipt="simulated-send")
        self.assertEqual(self.monitor.ack(event["id"], 123, 100001), "ACKNOWLEDGED")
        restarted = Monitor(Store(self.monitor.store.path.parent), config)
        records = restarted.apply(snapshot(160000))
        repeat = next(r for r in records if r["kind"] == "Protection")
        self.assertEqual((repeat["action"], repeat["delivery"]), ("REPEAT", "QUEUED"))
        self.assertTrue(claim(restarted.store, config, 160000))

    def test_deterministic_replay_and_recovery(self):
        fixture = dict(schema=1, config_version=self.config.version,
                       snapshots=[snapshot(), snapshot(130000, orders=[stop()])],
                       transport_latency_ms=25, delivery_ticks=[140000],
                       labels=[dict(severity="CRITICAL", scope="BTCUSDT:LONG:1", kind="Protection",
                                    at=100000, window_start=100000, window_end=101000, recovered_at=130000)])
        first = run(fixture, self.config)
        self.assertEqual(first, run(fixture, self.config))
        self.assertEqual(first["metrics"]["critical_recall"], 1)
        self.assertEqual(first["metrics"]["false_recovery_rate"], 0)
        self.assertEqual(first["undelivered"], 0)

    def test_source_loss_is_monitoring_warning(self):
        snap = snapshot()
        snap.update(positions=None, orders=None, errors={"positions": "read failed"})
        records = self.monitor.apply(snap)
        event = next(r for r in records if r["scope"] == "ACCOUNT" and r["kind"] == "Monitoring")
        self.assertEqual((event["severity"], event["delivery"]), ("WARNING", "QUEUED"))
