from copy import deepcopy
from dataclasses import asdict, replace
from decimal import Decimal
import io
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError

from ath.live.config import Config
from ath.live.adapters import BinanceSource, SourceError
from ath.demo.adapter import DemoSource, DEMO_HOST
from ath.live.intelligence.calculations import atr_wilder, cusum_step, dc_step, efficiency_ratio
from ath.live.intelligence.config import IntelligenceConfig, INTERVALS
from ath.live.intelligence.engine import process, read_summary, read_health
from ath.live.intelligence.evaluation import evaluate_research
from ath.live.metrics import market_metrics, evaluate
from ath.live.replay import compare, run
from ath.live.service import Monitor
from ath.live.store import Store
from ath.live.telegram import TelegramMonitoring

ROOT = Path(__file__).resolve().parents[1]
BASE = 1800000000


def bars(at=BASE, interval=60000, count=30, end="100", spread="0.05"):
    close, spread = Decimal(end), Decimal(spread)
    return [[(at // interval - count + i) * interval, str(close + spread), str(close - spread), str(close)]
            for i in range(count)]


def frame(at=BASE, close="100", side="LONG"):
    return dict(at=at, positions={f"BTCUSDT:{side}": dict(symbol="BTCUSDT", side=side, mode="BOTH",
                quantity="2", pnl="10", mark=close)}, orders=[], account={}, cm=False,
                fills={"BTCUSDT": []}, errors={}, candles={"BTCUSDT": bars(at, end=close)},
                research=dict(candles={"BTCUSDT": {tf: bars(at, interval, count=30)
                                      for tf, interval in INTERVALS.items() if tf != "1m"}}, errors={}, weight=2))


def config(**changes):
    return replace(Config(environment="demo", intelligence=IntelligenceConfig(enabled=True)), **changes)


def events(store):
    with store.transaction() as db:
        return [json.loads(row[0]) for row in db.execute("SELECT body FROM research_event ORDER BY at,id")]


class CalculationsTests(unittest.TestCase):
    def test_dc_monotonic_prices_emit_only_one_initial_direction_event(self):
        for prices in (range(100, 109), range(100, 91, -1)):
            state, emitted = {}, []
            for price in prices:
                state, event = dc_step(state, Decimal(price), 1, Decimal(".005"))
                if event:
                    emitted.append(event)
            self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted, ["DC_ADVERSE_REVERSAL"])

    def test_atr_hand_calculation_all_intervals_and_er(self):
        for interval in INTERVALS.values():
            sample = [[i * interval, "11", "9", "10"] for i in range(17)]
            self.assertEqual(atr_wilder(sample, 14, interval), Decimal(2))
        sample = [[0, "11", "9", "10"], [60000, "13", "11", "12"],
                  [120000, "14", "12", "13"], [180000, "17", "15", "16"]]
        self.assertEqual(atr_wilder(sample, 2), Decimal("3.25"))
        self.assertEqual(efficiency_ratio(sample, 3)["value"], Decimal(1))
        flat = bars(count=21, spread="0")
        self.assertTrue(efficiency_ratio(flat, 20)["flat"])
        with self.assertRaisesRegex(ValueError, "GAP"):
            atr_wilder(sample[:1] + sample[2:])

    def test_golden_baseline_atr_ewma_and_distance(self):
        closes = [Decimal(100) + Decimal(i % 7) / 10 + Decimal(i) / 20 for i in range(40)]
        sample = [[i * 60000, str(c + 2), str(c - 1), str(c)] for i, c in enumerate(closes)]
        tr = [max(c + 2 - (c - 1), abs(c + 2 - prior), abs(c - 1 - prior)) for c, prior in zip(closes[1:], closes)]
        expected_atr = sum(tr[:14]) / 14
        for value in tr[14:]:
            expected_atr = (13 * expected_atr + value) / 14
        returns = [math.log(float(b / a)) for a, b in zip(closes, closes[1:])]
        fast = slow = sum(r*r for r in returns[:14]) / 14
        for r in returns[14:]:
            fast, slow = .8 * fast + .2 * r*r, .96 * slow + .04 * r*r
        actual = market_metrics(sample, (2, 5), 30)
        self.assertEqual(actual["atr"], expected_atr)
        self.assertEqual(actual["ratio"], Decimal(str(math.sqrt(fast / slow))))
        row = dict(symbol="BTCUSDT", side="LONG", mode="BOTH", quantity="2", pnl="10", mark="110")
        p = dict(row=row, mfe="10", mae="10", risk="20")
        stop = dict(symbol="BTCUSDT", side="SELL", mode="BOTH", type="STOP_MARKET", safe=True,
                    whole=True, remaining=None, working="MARK_PRICE", trigger="100")
        snap = dict(at=2400000, candles={"BTCUSDT": sample}, orders=[stop])
        self.assertEqual(evaluate(p, snap, Config())["atr_distance"], Decimal(10) / expected_atr)

    def test_cusum_uses_previous_scale_and_direction_and_hysteresis(self):
        cfg = IntelligenceConfig()
        long, event = cusum_step({}, Decimal(100), Decimal(99), Decimal(".1"), 1, cfg)
        self.assertEqual(event, "CUSUM_PRESSURE")
        self.assertTrue(long["active"])
        favourable, event = cusum_step({}, Decimal(100), Decimal(99), Decimal(".1"), -1, cfg)
        self.assertEqual(favourable["value"], "0")
        self.assertIsNone(event)
        eased, event = cusum_step(long, Decimal(99), Decimal(101), Decimal(".1"), 1, cfg)
        self.assertEqual(event, "CUSUM_EASING")
        self.assertFalse(eased["active"])
        zero, event = cusum_step({}, Decimal(100), Decimal(99), Decimal(0), 1, cfg)
        self.assertEqual(zero["reason"], "CUSUM_WARMUP")

    def test_dc_tracks_extrema_and_marks_side(self):
        for direction, expected in ((1, "DC_ADVERSE_REVERSAL"), (-1, "DC_FAVOURABLE_REVERSAL")):
            state, _ = dc_step({}, Decimal(100), direction, Decimal(".005"))
            state, _ = dc_step(state, Decimal(102), direction, Decimal(".005"))
            state, event = dc_step(state, Decimal(101), direction, Decimal(".005"))
            self.assertEqual(event, expected)
            self.assertEqual(state["phase"], "DOWN")


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.store, self.cfg = Store(root.name), config()
        self.monitor = Monitor(self.store, self.cfg)

    def test_restart_dedup_quantity_change_and_new_lifecycle(self):
        first = frame()
        self.monitor.apply(first)
        second = frame(BASE + 60000)
        second["candles"]["BTCUSDT"] = first["candles"]["BTCUSDT"] + [[BASE, "99.05", "98.95", "99"]]
        second["positions"]["BTCUSDT:LONG"]["quantity"] = "3"
        second["fills"]["BTCUSDT"] = [dict(id=1, time=BASE+1, side="BUY", qty="1", positionSide="BOTH")]
        self.monitor.apply(second)
        saved = events(self.store)
        self.assertEqual({e["kind"] for e in saved}, {"CUSUM_PRESSURE", "DC_ADVERSE_REVERSAL"})
        self.assertTrue(all(e["lifecycle"] == 1 for e in saved))
        restarted = Monitor(Store(self.store.path.parent), self.cfg)
        restarted.apply(deepcopy(second))
        self.assertEqual(events(self.store), saved)
        uninterrupted = read_summary(self.store, self.monitor.read_status()[1]["BTCUSDT:LONG"], self.cfg.intelligence)
        self.assertTrue(uninterrupted["cusum"]["active"])
        third = frame(BASE+120000)
        third["positions"]["BTCUSDT:LONG"]["quantity"] = "3"
        third["fills"]["BTCUSDT"] = [dict(id=2, time=BASE+60001, side="SELL", qty="3", positionSide="BOTH"),
                                    dict(id=3, time=BASE+60002, side="BUY", qty="3", positionSide="BOTH")]
        restarted.apply(third)
        new = restarted.read_status()[1]["BTCUSDT:LONG"]
        self.assertNotEqual(new["id"], 1)
        self.assertFalse(read_summary(self.store, new, self.cfg.intelligence)["cusum"]["active"])

    def test_future_candles_filtered_stale_and_gap_do_not_signal(self):
        snap = frame()
        snap["research"]["candles"]["BTCUSDT"]["5m"] += [[BASE, "1000", "1", "900"]]
        self.monitor.apply(snap)
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        summary = read_summary(self.store, p, self.cfg.intelligence)
        self.assertEqual(summary["atr"]["5m"]["value"], "0.10")
        stale = frame(BASE+120000)
        stale["candles"] = snap["candles"]
        self.monitor.apply(stale)
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual(read_summary(self.store, p, self.cfg.intelligence)["quality"], "STALE")
        self.assertEqual(events(self.store), [])
        gap = frame(BASE+180000)
        gap["candles"]["BTCUSDT"].pop(-2)
        self.monitor.apply(gap)
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual(read_summary(self.store, p, self.cfg.intelligence)["reason"], "INTEL_GAP_OR_INVALID")
        self.assertEqual(events(self.store), [])

    def test_research_failure_cannot_rollback_baseline(self):
        for i, error in enumerate((ValueError("calculation"), __import__('sqlite3').OperationalError("db failure"),
                                   RuntimeError("unexpected research failure"), AttributeError("unexpected shape"))):
            at = BASE + i * 60000
            with patch("ath.live.intelligence.engine.process", side_effect=error), self.assertLogs("ath.live.service", "ERROR"):
                records = self.monitor.apply(frame(at))
            self.assertTrue(records)
            self.assertEqual(self.monitor.read_status()[0]["at"], at)
            with self.store.transaction() as db:
                self.assertGreater(db.execute("SELECT count(*) FROM decisions").fetchone()[0], 0)

    def test_research_sql_transaction_rolls_back_only_itself(self):
        self.monitor.apply(frame())
        import ath.live.intelligence.engine as engine
        original = engine.put_state
        def fail_after_write(db, key, body):
            original(db, key, body)
            raise __import__('sqlite3').OperationalError("injected research write failure")
        with self.store.transaction() as db:
            before = db.execute("SELECT count(*) FROM research_state").fetchone()[0]
        with patch.object(engine, "put_state", side_effect=fail_after_write), self.assertLogs("ath.live.service", "ERROR"):
            self.monitor.apply(frame(BASE+60000))
        with self.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM research_state").fetchone()[0], before)
        self.assertEqual(self.monitor.read_status()[0]["at"], BASE+60000)

    def test_config_version_reset_and_invalid_position(self):
        self.monitor.apply(frame())
        self.monitor.config = replace(self.cfg, intelligence=replace(self.cfg.intelligence, version="new-v2"))
        self.monitor.apply(frame(BASE+60000))
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual(read_summary(self.store, p, self.monitor.config.intelligence)["cusum"]["reason"], "CUSUM_WARMUP")
        broken = frame(BASE+120000)
        broken["positions"] = None
        self.monitor.apply(broken)
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        self.assertEqual(read_summary(self.store, p, self.monitor.config.intelligence)["quality"], "STALE")

    def test_restart_matches_continuous_and_gap_reset_is_explicit(self):
        first = frame()
        series = [first]
        for i, close in enumerate(("99", "101", "98"), 1):
            snap = frame(BASE + i * 60000)
            previous = series[-1]["candles"]["BTCUSDT"]
            c = Decimal(close)
            snap["candles"]["BTCUSDT"] = previous + [[BASE+(i-1)*60000, str(c+Decimal('.05')), str(c-Decimal('.05')), close]]
            series.append(snap)
        with TemporaryDirectory() as other:
            second = Monitor(Store(other), self.cfg)
            for i, snap in enumerate(series):
                self.monitor.apply(deepcopy(snap))
                if i == 2:
                    second = Monitor(Store(other), self.cfg)
                second.apply(deepcopy(snap))
            self.assertEqual(events(self.store), events(second.store))
            p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
            self.assertEqual(read_summary(self.store, p, self.cfg.intelligence),
                             read_summary(second.store, p, self.cfg.intelligence))
        # A contiguous window which can no longer bridge the checkpoint resets,
        # rather than inventing a return across the missing interval.
        snap = frame(BASE + 60 * 60000)
        self.monitor.apply(snap)
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        summary = read_summary(self.store, p, self.cfg.intelligence)
        self.assertEqual(summary["cusum"]["reason"], "CUSUM_GAP")

    def test_invalid_timeframe_does_not_discard_other_results(self):
        snap = frame()
        snap["research"]["candles"]["BTCUSDT"]["5m"][0][1] = "invalid"
        self.monitor.apply(snap)
        p = self.monitor.read_status()[1]["BTCUSDT:LONG"]
        atr = read_summary(self.store, p, self.cfg.intelligence)["atr"]
        self.assertEqual(atr["5m"]["quality"], "UNKNOWN")
        self.assertEqual(atr["4h"]["quality"], "VALID")

    def test_contiguous_catch_up_retains_historical_events_without_reset(self):
        first = frame()
        self.monitor.apply(first)
        catch_up = frame(BASE+180000)
        catch_up["candles"]["BTCUSDT"] = first["candles"]["BTCUSDT"] + [
            [BASE, "99.05", "98.95", "99"],
            [BASE+60000, "98.05", "97.95", "98"],
            [BASE+120000, "97.05", "96.95", "97"]]
        self.monitor.apply(catch_up)
        historical = [e for e in events(self.store) if e["historical"]]
        self.assertEqual({e["kind"] for e in historical}, {"CUSUM_PRESSURE", "DC_ADVERSE_REVERSAL"})
        self.assertTrue(all(e["at"] == BASE+60000 for e in historical))
        result = evaluate_research(historical, [], [])
        self.assertEqual(result["historical_events"], 2)
        self.assertEqual(result["union"]["raw_detection_count"], 0)
        saved = events(self.store)
        self.monitor.apply(deepcopy(catch_up))
        self.assertEqual(events(self.store), saved)

    def test_budget_health_counter_survives_restart_deduplicates_and_recovers(self):
        def blocked(at):
            snap = frame(at)
            snap["research"].update(errors={"budget": "RESEARCH_BUDGET"}, reserve=181, cycle_budget=180)
            return snap
        self.monitor.apply(blocked(BASE))
        self.assertEqual(read_health(self.store, self.cfg.intelligence)["budget_blocked_consecutive"], 1)
        self.monitor.apply(blocked(BASE))
        self.assertEqual(read_health(self.store, self.cfg.intelligence)["budget_blocked_consecutive"], 1)
        restarted = Monitor(Store(self.store.path.parent), self.cfg)
        restarted.apply(blocked(BASE+60000))
        health = read_health(self.store, self.cfg.intelligence)
        self.assertEqual((health["state"], health["budget_blocked_consecutive"], health["valid_1m"]), ("BUDGET_BLOCKED", 2, 1))
        handler = TelegramMonitoring(restarted, Mock(), Mock(), 123)
        with patch("ath.live.telegram.now_ms", return_value=BASE+60000):
            text = handler.status(*restarted.read_status())
            detail = handler.intel(["BTCUSDT"])
        self.assertIn("BUDGET_BLOCKED", text)
        self.assertIn("reserve/budget: 181/180", text)
        self.assertIn("budget bị chặn liên tiếp: 2", text)
        self.assertIn("BUDGET_BLOCKED", detail)
        restarted.apply(frame(BASE+120000))
        recovered = read_health(self.store, self.cfg.intelligence)
        self.assertEqual((recovered["state"], recovered["budget_blocked_consecutive"]), ("READY", 0))

    def test_health_distinguishes_warmup_degradation_empty_and_stale(self):
        from ath.live.intelligence.presentation import health_line
        warm = frame()
        warm["research"]["candles"] = {}
        self.monitor.apply(warm)
        self.assertEqual(read_health(self.store, self.cfg.intelligence)["state"], "WARMING_UP")
        invalid = frame(BASE+60000)
        invalid["research"]["candles"]["BTCUSDT"]["4h"][0][1] = "broken"
        self.monitor.apply(invalid)
        health = read_health(self.store, self.cfg.intelligence)
        self.assertEqual(health["state"], "DEGRADED")
        self.assertIn("STALE (lần cuối: DEGRADED)", health_line(health, BASE+300000, 120000))
        empty = frame(BASE+120000)
        empty["positions"] = {}
        self.monitor.apply(empty)
        self.assertEqual(read_health(self.store, self.cfg.intelligence)["state"], "NO_POSITIONS")


class TransportTests(unittest.TestCase):
    def source(self, transport=None):
        source = DemoSource("fixture-key", "fixture-secret", config(), None, transport=transport or Mock(), clock=lambda: 100)
        source.offset, source.offset_at, source.research_reserve = BASE, 100, 147
        return source

    def test_research_timeout_caps_and_pinned_demo_host(self):
        transport = Mock(side_effect=lambda *a, **kw: io.BytesIO(b'[]'))
        source = self.source(transport)
        args = ("https://fapi.binance.com", "/fapi/v1/markPriceKlines", {}, 2)
        source.read(*args, channel="research", timeout=2)
        self.assertEqual(transport.call_args.kwargs["timeout"], 2)
        self.assertTrue(transport.call_args.args[0].full_url.startswith(DEMO_HOST))
        with self.assertRaisesRegex(SourceError, "RESEARCH_BUDGET"):
            source.read(*args, channel="research", timeout=2)
        self.assertEqual(transport.call_count, 1)
        source.research_used = source.research_requests = 0
        source.research_recent.extend([(100, 18)])
        with self.assertRaisesRegex(SourceError, "RESEARCH_BUDGET"):
            source.read(*args, channel="research", timeout=2)
        with self.assertRaises(SourceError):
            source.read(*args, channel="research", timeout=8)

    def test_reserve_and_signed_research_are_rejected_before_request(self):
        transport = Mock()
        source = self.source(transport)
        source.research_reserve = 200
        for kwargs in ({"channel": "research", "timeout": 2}, {"channel": "research", "timeout": 2, "signed": True}):
            with self.assertRaises(SourceError):
                source.read(DEMO_HOST, "/fapi/v1/markPriceKlines", {}, 2, **kwargs)
        transport.assert_not_called()

    def test_research_429_418_share_backoff_without_baseline_errors(self):
        for status in (429, 418):
            transport = Mock(side_effect=HTTPError(DEMO_HOST, status, "limited", {"Retry-After": "60"}, io.BytesIO(b'{}')))
            source = self.source(transport)
            snap = frame()
            source.collect_research(snap, {})
            self.assertEqual(snap["errors"], {})
            self.assertTrue(snap["research"]["errors"])
            self.assertEqual(source.blocked_until, 160)
            with self.assertRaises(SourceError):
                source.read(DEMO_HOST, "/fapi/v1/time", {}, 1)
            self.assertEqual(transport.call_count, 1)

    def test_research_never_fetches_1m_and_reuses_cache(self):
        source = self.source()
        def response(host, path, params, weight, **kwargs):
            interval = INTERVALS[params["interval"]]
            return [[at, close, high, low, close, '0', at+interval-1] for at, high, low, close in bars(interval=interval)]
        source.read = Mock(side_effect=response)
        snap = frame()
        original = deepcopy(snap["candles"])
        for _ in range(4):
            source.collect_research(snap, {})
        self.assertEqual({call.args[2]["interval"] for call in source.read.call_args_list}, {"5m", "15m", "1h", "4h"})
        source.collect_research(snap, {})
        self.assertEqual(source.read.call_count, 4)
        self.assertEqual(snap["candles"], original)

    def test_collect_integrates_one_optional_call_after_baseline_and_isolates_fault(self):
        from urllib.parse import parse_qs, urlsplit
        order = []
        def transport(request, **kwargs):
            query = parse_qs(urlsplit(request.full_url).query)
            tf = query["interval"][0]
            order.append(tf)
            interval = INTERVALS[tf]
            rows = [[at, close, high, low, close, '0', at+interval-1]
                    for at, high, low, close in bars(interval=interval)]
            return io.BytesIO(json.dumps(rows).encode())
        source = self.source(transport)
        raw = [dict(symbol="BTCUSDT", positionSide="BOTH", positionAmt="2", unRealizedProfit="10", markPrice="100")]
        source.private = Mock(side_effect=lambda path, weight, **kw: raw if path == "um/positionRisk" else {} if path == "account" else [])
        snap = source.collect({})
        self.assertEqual(order[0], "1m")
        self.assertEqual(len(order), 2)
        self.assertEqual(snap["research"]["requests"], 1)
        self.assertEqual(snap["research"]["weight"], 2)
        self.assertFalse(snap["errors"])
        with patch.object(source, "collect_research", side_effect=ValueError("injected fetch failure")):
            broken = source.collect({})
        self.assertFalse(broken["errors"])
        self.assertEqual(broken["research"]["errors"]["fetch"], "RESEARCH_ERROR")


class InterfaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_intel_formats_observation_snapshot_and_event_in_configured_zone(self):
        from ath.live.intelligence.presentation import formatted_time, render
        self.assertEqual(formatted_time(0), "1970-01-01T07:00:00+07:00")
        self.assertEqual(formatted_time(0, "UTC"), "1970-01-01T00:00:00+00:00")
        self.assertEqual(formatted_time(None), "N/A")
        with TemporaryDirectory() as root:
            monitor = Monitor(Store(root), config(zone="UTC"))
            monitor.apply(frame())
            p = monitor.read_status()[1]["BTCUSDT:LONG"]
            summary = read_summary(monitor.store, p, monitor.config.intelligence)
            summary["dc"]["last_event_at"] = BASE
            text = render(p, summary, BASE, 120000, zone="UTC")
            for label in ("Bắt đầu quan sát:", "Snapshot:", "Nến đóng:"):
                self.assertIn(label + " " + formatted_time(BASE, "UTC"), text)
            self.assertNotIn("observed_from_ms", text)
            self.assertNotIn("snapshot_ms", text)
            self.assertNotIn("close_ms", text)
            handler = TelegramMonitoring(monitor, Mock(), Mock(), 123)
            self.assertIn("Bắt đầu quan sát: " + formatted_time(BASE, "UTC"), handler.intel(["BTCUSDT"]))

    async def test_intel_command_off_no_lifecycle_side_alias_and_stale(self):
        with TemporaryDirectory() as root:
            monitor = Monitor(Store(root), config())
            handler = TelegramMonitoring(monitor, Mock(), Mock(), 123)
            self.assertIn("Không có vị thế", handler.intel(["BTCUSDT"]))
            monitor.apply(frame())
            handler.environment = "demo"
            reply = AsyncMock()
            update = SimpleNamespace(message=SimpleNamespace(text="/intel BTCUSDT BUY", reply_text=reply))
            await handler.command(update, SimpleNamespace(args=["BTCUSDT", "BUY"]))
            text = reply.call_args.args[0]
            self.assertIn("INTEL: RESEARCH", text)
            self.assertIn("STALE", text)
            self.assertIn("ATR14 4h", text)
            self.assertEqual(handler.intel(["BTCUSDT", "LONG"]), handler.intel(["BTCUSDT", "BUY"]))
            self.assertIn("INTEL: RESEARCH", handler.intel(["BTCUSDT"]))
            both = frame(BASE+60000)
            both["positions"]["BTCUSDT:SHORT"] = dict(both["positions"]["BTCUSDT:LONG"], side="SHORT", mode="SHORT")
            monitor.apply(both)
            self.assertIn("nhiều side", handler.intel(["BTCUSDT"]))
            monitor.config = replace(monitor.config, intelligence=IntelligenceConfig())
            self.assertIn("INTEL: OFF", handler.intel(["BTCUSDT"]))

    async def test_strict_config_and_demo_scope(self):
        for data in ({"enabledd": True}, {"mode": "notify"}, {"enabled": "true"}, {"research_request_cap": 2}):
            with self.assertRaises(ValueError):
                IntelligenceConfig.load(data)
        with TemporaryDirectory() as root:
            path = Path(root) / "policy.json"
            for data in ({"environment": "live", "intelligence": {"enabled": True}},
                         {"unknown_field": True}, {"intelligence": {"enabledd": True}}):
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    Config.load(path)

    async def test_replay_v2_is_deterministic_and_baseline_tables_unchanged(self):
        cfg = config()
        first, second = frame(), frame(BASE+60000)
        second["candles"]["BTCUSDT"] = first["candles"]["BTCUSDT"] + [[BASE, "99.05", "98.95", "99"]]
        fixture = dict(schema=2, config_version=cfg.version, intelligence_config=asdict(cfg.intelligence),
                       snapshots=[first, second], research_labels=[dict(kind="ADVERSE_PRICE_MOVE", split="evaluation",
                       symbol="BTCUSDT", side="LONG", lifecycle=1, at=BASE+90000, regime="TREND",
                       window_start=BASE+60000, window_end=BASE+90000)])
        result = compare(fixture, cfg)
        self.assertTrue(result["baseline_unchanged"])
        self.assertEqual(run(fixture, cfg), run(fixture, cfg))
        evaluation = result["enhanced"]["research"]["evaluation"]
        self.assertEqual(evaluation["status"], "INSUFFICIENT_DATA")
        self.assertEqual(evaluation["union"]["recall"], 1)
        self.assertEqual(evaluation["union"]["duplicate_detections"], 1)
        self.assertEqual(result["enhanced"]["outbox"], result["baseline"]["outbox"])
        # Protection CRITICAL is not a price-pressure label.
        ignored = evaluate_research([], [{"kind": "Protection", "severity": "CRITICAL"}], [])
        self.assertEqual(ignored["labels"], 0)

    async def test_frozen_fixture_comparison_and_partition_excludes_calibration(self):
        cfg = Config.load(ROOT / "config/monitor-demo-research.json")
        fixture = json.loads((ROOT / "tests/fixtures/intel-replay-v2.json").read_text(encoding="utf-8"))
        result = compare(fixture, cfg)
        self.assertTrue(result["baseline_unchanged"])
        self.assertEqual(result["enhanced"]["research"]["evaluation"]["status"], "INSUFFICIENT_DATA")
        event = dict(id="x", kind="CUSUM_PRESSURE", algorithm="cusum", at=10, observed_at=10,
                     symbol="BTCUSDT", side="LONG", lifecycle=1)
        evaluation = evaluate_research([event], [], [], {"calibration": [[0, 20]], "evaluation": [[20, 40]]})
        self.assertEqual(evaluation["union"]["duplicate_detections"], 0)
        with self.assertRaisesRegex(ValueError, "overlap"):
            evaluate_research([], [], [], {"calibration": [[0, 30]], "evaluation": [[20, 40]]})

    async def test_intel_owner_guard_rejects_non_owner_and_group(self):
        import bot
        from telegram.ext import ApplicationHandlerStop
        for user, chat_type in ((999, "private"), (123, "group")):
            update = SimpleNamespace(effective_user=SimpleNamespace(id=user),
                                     effective_chat=SimpleNamespace(id=123, type=chat_type))
            with patch.dict(__import__('os').environ, {"TELEGRAM_OWNER_USER_ID": "123", "TELEGRAM_OWNER_CHAT_ID": "123"}):
                with self.assertRaises(ApplicationHandlerStop):
                    await bot.require_owner(update, None)

    async def test_research_modules_cannot_import_write_or_alert_ports(self):
        import ast
        for path in (ROOT / "ath/live/intelligence").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom):
                    self.assertFalse(any(word in (node.module or "") for word in ("demo", "adapter", "execution", "alerts", "orders")))
