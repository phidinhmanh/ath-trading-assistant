import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs

from ath.live.config import Config
from ath.live.service import Monitor
from ath.live.store import Store
from ath.live.telegram import deliver_once, TelegramMonitoring
from test_demo_notifications import snapshot


class NotificationDeliveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.config = Config.load(Path(__file__).resolve().parents[1] / "config/monitor-demo.json")
        self.monitor = Monitor(Store(self.root.name), self.config)
        self.app = SimpleNamespace(bot=SimpleNamespace(token="123456:telegram-fixture-token"))
        self.records = self.monitor.apply(snapshot())

    def status(self):
        with self.monitor.store.transaction() as db:
            return dict(db.execute("SELECT status,attempts,receipt FROM outbox ORDER BY due LIMIT 1").fetchone())

    @staticmethod
    def ok(message=100):
        return io.BytesIO(json.dumps({"ok": True, "result": {"message_id": message}}).encode())

    async def test_critical_send_ack_repeat_and_no_resend_after_receipt(self):
        opener = Mock()
        opener.open.side_effect = [self.ok(100), self.ok(101)]
        with patch("ath.live.watchdog.build_opener", return_value=opener), \
             patch("ath.live.telegram.now_ms", return_value=100000):
            await deliver_once(self.app, self.monitor.store, self.config, 123)
            self.assertEqual(self.status()["status"], "SENT")
            request = opener.open.call_args.args[0]
            self.assertEqual(request.get_method(), "POST")
            payload = parse_qs(request.data.decode())
            body = payload["text"][0]
            entities = json.loads(payload["entities"][0])
            self.assertEqual([entity["type"] for entity in entities], ["code"])
            self.assertIn("Cần kiểm tra ngay · BTCUSDT LONG", body)
            self.assertIn("Chưa có Stop Loss", body)
            await deliver_once(self.app, Store(self.root.name), self.config, 123)
            self.assertEqual(opener.open.call_count, 1)
            event_id = next(r["id"] for r in self.records if r["kind"] == "Protection")
            reply = AsyncMock()
            handler = TelegramMonitoring(self.monitor, Mock(), Mock(), 123)
            update = SimpleNamespace(message=SimpleNamespace(text="/ack "+event_id, reply_text=reply),
                                     effective_user=SimpleNamespace(id=123))
            await handler.command(update, SimpleNamespace(args=[event_id]))
            self.assertEqual(reply.call_args.args[0], "ACKNOWLEDGED")
            self.monitor.apply(snapshot(160000))
        with patch("ath.live.watchdog.build_opener", return_value=opener), \
             patch("ath.live.telegram.now_ms", return_value=160000):
            await deliver_once(self.app, self.monitor.store, self.config, 123)
        self.assertEqual(opener.open.call_count, 2)
        repeat_body = parse_qs(opener.open.call_args.args[0].data.decode())["text"][0]
        self.assertIn("Nhắc lại", repeat_body)

    async def test_telegram_429_honors_retry_after_then_sends(self):
        opener = Mock()
        opener.open.side_effect = [HTTPError("https://telegram.fixture", 429, "limited", {},
            io.BytesIO(b'{"parameters":{"retry_after":10}}')), self.ok()]
        with patch("ath.live.watchdog.build_opener", return_value=opener):
            for now in (100000, 109999):
                with patch("ath.live.telegram.now_ms", return_value=now):
                    await deliver_once(self.app, self.monitor.store, self.config, 123)
            self.assertEqual(opener.open.call_count, 1)
            self.assertEqual(self.status()["status"], "PENDING")
            with patch("ath.live.telegram.now_ms", return_value=110000):
                await deliver_once(self.app, self.monitor.store, self.config, 123)
        self.assertEqual(self.status()["status"], "SENT")
        self.assertEqual(opener.open.call_count, 2)

    async def test_telegram_403_is_terminal_not_infinite_retry(self):
        opener = Mock()
        opener.open.side_effect = HTTPError("https://telegram.fixture", 403, "blocked", {}, io.BytesIO(b'{}'))
        with patch("ath.live.watchdog.build_opener", return_value=opener):
            for now in (100000, 200000):
                with patch("ath.live.telegram.now_ms", return_value=now):
                    await deliver_once(self.app, self.monitor.store, self.config, 123)
        self.assertEqual(self.status()["status"], "FAILED")
        self.assertEqual(opener.open.call_count, 1)

    async def test_timeout_remains_unknown_across_restart_until_confirmed(self):
        opener = Mock()
        opener.open.side_effect = [TimeoutError("after request"), self.ok()]
        with patch("ath.live.watchdog.build_opener", return_value=opener):
            with patch("ath.live.telegram.now_ms", return_value=100000):
                await deliver_once(self.app, self.monitor.store, self.config, 123)
            self.assertEqual(self.status()["status"], "UNKNOWN")
            restarted = Store(self.root.name)
            with patch("ath.live.telegram.now_ms", return_value=129999):
                await deliver_once(self.app, restarted, self.config, 123)
            self.assertEqual(opener.open.call_count, 1)
            with patch("ath.live.telegram.now_ms", return_value=130000):
                await deliver_once(self.app, restarted, self.config, 123)
        self.assertEqual(self.status()["status"], "SENT")
        self.assertEqual(opener.open.call_count, 2)
