from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4
from dataclasses import replace

from ath.__main__ import application
from ath.config import Config
from ath.telegram import handle_update


def update(text="/market BTCUSDT BUY 100", *, number=1, owner=123, chat=123, kind="private"):
    return {"update_id": number, "message": {
        "from": {"id": owner}, "chat": {"id": chat, "type": kind}, "text": text}}


class DryRunTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = replace(Config.load(Path("ath/dry-run.example.json")), account=uuid4().hex)

    def calls(self, manager):
        return manager.exchange.db.execute("SELECT count(*) FROM submission").fetchone()[0]

    def test_replay_conflict_and_restart_status(self):
        with application(self.config, self.root) as manager:
            first = handle_update(update(), manager)
            self.assertEqual(first["status"], "ACCEPTED")
            self.assertEqual(handle_update(update("/market BTCUSDT BUY 100.00"), manager), first)
            self.assertIn("error", handle_update(update("/market BTCUSDT SELL 100"), manager))
            self.assertEqual(self.calls(manager), 1)
        with application(self.config, self.root) as manager:
            self.assertEqual(handle_update(update("/status 1"), manager), first)
            self.assertEqual(self.calls(manager), 1)
            states = manager.store.db.execute("SELECT status FROM audit ORDER BY id").fetchall()
            self.assertEqual([row[0] for row in states], ["SUBMITTING", "ACCEPTED"])

    def test_rejections_have_zero_submissions(self):
        with application(self.config, self.root) as manager:
            for item in (update(owner=1), update(chat=1), update(kind="group"),
                         update("/market ETHUSDT BUY 100"), update("/market BTCUSDT BUY 49"),
                         update("/market BTCUSDT BUY 501"), update("/market BTCUSDT BUY NaN")):
                self.assertIn("error", handle_update(item, manager))
            self.assertEqual(self.calls(manager), 0)

    def test_missing_limit_prevents_startup(self):
        path = self.root / "config.json"
        fixture = json.loads(Path("ath/dry-run.example.json").read_text())
        del fixture["max_notional"]
        path.write_text(json.dumps(fixture), encoding="utf-8")
        with patch("ath.adapter.DryRunExchange.submit_market") as submit:
            with self.assertRaises(KeyError):
                with application(Config.load(path), self.root):
                    self.fail("Missing limit must fail startup")
            submit.assert_not_called()

    def test_timeout_reconciles_after_restart_without_second_submission(self):
        with application(self.config, self.root, timeout_after_accept=True) as manager:
            with patch.object(manager.exchange, "lookup", return_value=None):
                result = handle_update(update(), manager)
                self.assertEqual(result["status"], "UNKNOWN")
                self.assertFalse(manager.ready)
                self.assertIn("error", handle_update(update(number=2), manager))
            self.assertEqual(self.calls(manager), 1)
        with application(self.config, self.root) as manager:
            recovered = handle_update(update("/status 1"), manager)
            self.assertEqual(recovered["client_id"], result["client_id"])
            self.assertEqual(recovered["status"], "ACCEPTED")
            self.assertTrue(manager.ready)
            self.assertEqual(handle_update(update(), manager), recovered)
            self.assertEqual(self.calls(manager), 1)

    def test_store_failure_before_send(self):
        with application(self.config, self.root) as manager:
            manager.store.db.execute("""
                CREATE TRIGGER fail_audit BEFORE INSERT ON audit
                BEGIN SELECT RAISE(ABORT, 'audit disk failure'); END
            """)
            with patch.object(manager.exchange, "submit_market", wraps=manager.exchange.submit_market) as submit:
                self.assertEqual(handle_update(update(), manager)["error"], "Storage unavailable")
                submit.assert_not_called()
            self.assertIsNone(manager.store.get("1"))
            self.assertFalse(manager.ready)

    def test_second_executor_rejected_even_with_different_state_directory(self):
        with application(self.config, self.root) as manager:
            with self.assertRaisesRegex(RuntimeError, "executor lock"):
                with application(self.config, self.root / "other"):
                    self.fail("Second executor must not start")
            self.assertEqual(self.calls(manager), 0)

    def test_unknown_reconciliation_does_not_repeat_audit(self):
        with application(self.config, self.root) as manager:
            manager.store.record("1", "SUBMITTING", payload="[]", client_id="missing", quantity="1")
            manager.reconcile()
            manager.reconcile()
            self.assertFalse(manager.ready)
            states = manager.store.db.execute("SELECT status FROM audit ORDER BY id")
            self.assertEqual([row[0] for row in states], ["SUBMITTING", "UNKNOWN"])

    def test_exchange_deduplicates_direct_submission(self):
        with application(self.config, self.root) as manager:
            for _ in range(2):
                self.assertEqual(manager.exchange.submit_market("same", "BTCUSDT", "BUY", 1), "ACCEPTED")
            self.assertEqual(self.calls(manager), 1)

    def test_config_rejects_market_array(self):
        path = self.root / "invalid.json"
        path.write_text('{"markets":[]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "markets object"):
            Config.load(path)
