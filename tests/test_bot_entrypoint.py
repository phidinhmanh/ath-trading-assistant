import unittest
import os
from tempfile import TemporaryDirectory
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import bot


class ReadOnlyEntryTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_demo_registers_adopt_aliases_before_help_fallback(self):
        from telegram.ext import CommandHandler, MessageHandler
        app = Mock()
        app.bot_data = {}
        builder = Mock()
        builder.token.return_value = builder
        builder.post_init.return_value = builder
        builder.build.return_value = app
        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "demo", "TELEGRAM_DEMO_BOT_TOKEN": "demo-token",
                                    "TELEGRAM_OWNER_USER_ID": "123", "TELEGRAM_OWNER_CHAT_ID": "123"}, clear=True), \
             patch("sys.argv", ["bot.py"]), \
             patch.object(bot.Application, "builder", return_value=builder), \
             patch.object(bot, "get_binance_client"):
            bot.main()
        handlers = [call.args[0] for call in app.add_handler.call_args_list]
        fallback = next(i for i, h in enumerate(handlers) if isinstance(h, MessageHandler))
        for command in ("adopt", "adpot", "adpto"):
            index, handler = next((i, h) for i, h in enumerate(handlers)
                                  if isinstance(h, CommandHandler) and command in h.commands)
            self.assertLess(index, fallback)
            self.assertIs(handler.callback, bot.monitoring_unavailable)

    async def test_adpot_persists_lifecycle_and_risk_through_real_monitor(self):
        from ath.live.config import Config
        from ath.live.metrics import evaluate
        from ath.live.service import Monitor
        from ath.live.store import Store
        from ath.live.telegram import TelegramMonitoring
        with TemporaryDirectory() as root:
            monitor = Monitor(Store(root), Config())
            row = dict(symbol="BTCUSDT", side="LONG", mode="BOTH",
                       quantity="0.002", pnl="10", mark="50000")
            snapshot = dict(at=100000, positions={"BTCUSDT:LONG": row}, orders=[],
                            account={}, cm=False, candles={}, fills={}, errors={})
            monitor.apply(snapshot)
            original_id = monitor.read_status()[1]["BTCUSDT:LONG"]["id"]
            reply = AsyncMock()
            update = SimpleNamespace(message=SimpleNamespace(
                text="/adpot BTCUSDT BUY 20", reply_text=reply),
                effective_user=SimpleNamespace(id=123))
            handler = SimpleNamespace(monitor=monitor)
            context = SimpleNamespace(args=["BTCUSDT", "BUY", "20"])
            with patch("ath.live.telegram.now_ms", return_value=100000):
                await TelegramMonitoring.command(handler, update, context)
            self.assertIn("Đã tiếp quản", reply.call_args.args[0])
            restored = Monitor(Store(root), Config()).read_status()[1]["BTCUSDT:LONG"]
            self.assertTrue(restored["adopted"])
            self.assertEqual(restored["id"], original_id)
            self.assertEqual(Decimal(restored["risk"]), Decimal(20))
            self.assertEqual(evaluate(restored, snapshot, Config())["r"], Decimal("0.5"))
            # An expired observation cannot overwrite the persisted baseline.
            with patch("ath.live.telegram.now_ms", return_value=300000):
                await TelegramMonitoring.command(handler, update,
                    SimpleNamespace(args=["BTCUSDT", "BUY", "99"]))
            self.assertIn("chưa được đối soát", reply.call_args.args[0])
            self.assertEqual(Decimal(monitor.read_status()[1]["BTCUSDT:LONG"]["risk"]), Decimal(20))

    async def test_adopt_alias_and_buy_sell_reach_monitor_with_internal_side(self):
        from ath.live.telegram import TelegramMonitoring
        monitor = Mock()
        monitor.mutate_position.return_value = {"id": 7, "adopted": True, "risk": "20"}
        handler = SimpleNamespace(monitor=monitor)
        for command, public, internal in (("adopt", "BUY", "LONG"), ("adpot", "SELL", "SHORT"),
                                          ("adpto", "BUY", "LONG")):
            message = SimpleNamespace(text=f"/{command} BTCUSDT {public} 20", reply_text=AsyncMock())
            update = SimpleNamespace(message=message, effective_user=SimpleNamespace(id=123))
            await TelegramMonitoring.command(handler, update,
                                            SimpleNamespace(args=["BTCUSDT", public, "20"]))
            call = monitor.mutate_position.call_args.args
            self.assertEqual(call[:3], ("adopt", "BTCUSDT", internal))
            self.assertIn("Đã tiếp quản", message.reply_text.call_args.args[0])

    async def test_disabled_monitoring_explains_adopt_instead_of_generic_help(self):
        reply = AsyncMock()
        await bot.monitoring_unavailable(SimpleNamespace(message=SimpleNamespace(reply_text=reply)), None)
        self.assertIn("chưa bật Monitoring", reply.call_args.args[0])

    async def test_telegram_tokens_are_isolated_without_fallback(self):
        with patch.dict(os.environ, {"TELEGRAM_DEMO_BOT_TOKEN": "demo-token"}, clear=True):
            self.assertEqual(bot.telegram_token_for("demo"), "demo-token")
            with self.assertRaisesRegex(ValueError, "TELEGRAM_BOT_TOKEN"):
                bot.telegram_token_for("live")
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "live-token"}, clear=True):
            self.assertEqual(bot.telegram_token_for("live"), "live-token")
            with self.assertRaisesRegex(ValueError, "TELEGRAM_DEMO_BOT_TOKEN"):
                bot.telegram_token_for("demo")
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "same", "TELEGRAM_DEMO_BOT_TOKEN": "same"}, clear=True):
            with self.assertRaisesRegex(ValueError, "separate"):
                bot.telegram_token_for("demo")

    async def test_conflict_log_distinguishes_polling_from_webhook(self):
        from telegram.error import Conflict
        for message, expected in (("terminated by other getUpdates request", "Another getUpdates"),
                                  ("can't use getUpdates while webhook is active", "Webhook is active")):
            with self.assertLogs(bot.logger, level="ERROR") as logs:
                await bot.report_read_error(None, SimpleNamespace(error=Conflict(message)))
            self.assertIn(expected, logs.output[0])

    async def test_environment_selection_defaults_overrides_and_conflicts(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(bot.resolve_environment(None), "demo")
        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "live"}):
            self.assertEqual(bot.resolve_environment(None), "live")
            self.assertEqual(bot.resolve_environment("demo"), "demo")
            self.assertEqual(bot.resolve_environment(None, demo_trading=True), "demo")
        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "invalid"}):
            with self.assertRaises(ValueError):
                bot.resolve_environment(None)
        for environment, flags in (("live", {"demo_trading": True}),
                                   ("demo", {"portfolio_margin": True})):
            with self.assertRaises(ValueError):
                bot.resolve_environment(environment, **flags)

    async def test_position_read_failure_is_not_reported_as_flat(self):
        exchange = SimpleNamespace(fetch_positions=lambda: (_ for _ in ()).throw(RuntimeError("offline")))
        with patch.object(bot, "client", exchange):
            with self.assertRaises(RuntimeError):
                await bot.get_positions()

    async def test_read_only_execution_command_never_calls_exchange(self):
        exchange = SimpleNamespace(create_order=AsyncMock())
        reply = AsyncMock()
        with patch.object(bot, "client", exchange):
            await bot.trading_unavailable(SimpleNamespace(message=SimpleNamespace(reply_text=reply)), None)
        exchange.create_order.assert_not_called()
        self.assertIn("chỉ đọc", reply.call_args.args[0])

    async def test_help_does_not_advertise_removed_legacy_configuration(self):
        text = bot.read_help("TESTNET · Futures Demo")
        self.assertNotIn("/settings", text)
        self.assertNotIn("/listsymbols", text)
        self.assertIn("/positions", text)
