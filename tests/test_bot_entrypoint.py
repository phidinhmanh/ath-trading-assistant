import unittest
import os
from io import StringIO
from tempfile import TemporaryDirectory
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import bot


class ReadOnlyEntryTests(unittest.IsolatedAsyncioTestCase):
    async def test_builtin_demo_config_applies_limits_without_extra_env(self):
        from ath.demo.config import DemoConfig

        with patch.dict(os.environ, {}, clear=True):
            config = DemoConfig.load()
        self.assertEqual(config.symbols, {"BTCUSDT", "ETHUSDT"})
        self.assertEqual(config.max_notional, "100")
        self.assertEqual((config.order_limit_10s, config.order_limit_1m), (1, 4))

    async def test_railway_volume_keeps_existing_database_and_explicit_override(self):
        from pathlib import Path

        with TemporaryDirectory() as root, patch.dict(os.environ, {"RAILWAY_VOLUME_MOUNT_PATH": root}, clear=True):
            with patch.object(Path, "exists", return_value=False):
                self.assertEqual(bot.demo_state_directory(None), Path(root) / "demo")
            with patch.object(Path, "exists", return_value=True):
                self.assertEqual(bot.demo_state_directory(None), Path(".ath-demo"))
            with patch.dict(os.environ, {"ATH_DEMO_STATE": "existing-state"}):
                self.assertEqual(bot.demo_state_directory(None), Path("existing-state"))

    async def test_explicit_testnet_starts_demo_execution_with_env_only(self):
        from pathlib import Path
        from ath.demo.config import DemoConfig

        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "testnet", "TELEGRAM_DEMO_BOT_TOKEN": "demo-token",
                                    }, clear=True), \
             patch("sys.argv", ["bot.py"]), patch("ath.demo.telegram.run") as run:
            bot.main()
            self.assertEqual(DemoConfig.load().max_notional, "100")
        config, monitor, state = run.call_args.args
        self.assertIsNone(config)
        self.assertEqual(monitor.name, "monitor-demo-research.json")
        self.assertTrue(monitor.is_file())
        self.assertEqual(state, Path(".ath-demo"))

    async def test_demo_execution_rejects_invalid_limit_override(self):
        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "demo", "TELEGRAM_DEMO_BOT_TOKEN": "demo-token",
                                    "ATH_DEMO_MAX_NOTIONAL": "0",
                                    "TELEGRAM_OWNER_USER_ID": "123", "TELEGRAM_OWNER_CHAT_ID": "123"}, clear=True), \
             patch("sys.argv", ["bot.py"]), \
             patch.object(bot.Application, "builder") as builder, \
             patch("sys.stderr", new_callable=StringIO) as stderr:
            with self.assertRaises(SystemExit) as exit_info:
                bot.main()
            self.assertEqual(exit_info.exception.code, 2)
        self.assertIn("Invalid Demo limits", stderr.getvalue())
        builder.assert_not_called()

    async def test_monitoring_env_boolean_and_demo_source_isolation(self):
        from ath.demo.adapter import DemoSource
        from ath.live.store import Store
        with patch.dict(os.environ, {"ATH_MONITORING": "true"}, clear=True):
            self.assertTrue(bot.env_bool("ATH_MONITORING"))
        with patch.dict(os.environ, {"ATH_MONITORING": "wrong"}, clear=True):
            with self.assertRaises(ValueError):
                bot.env_bool("ATH_MONITORING")
        with TemporaryDirectory() as root, patch("ath.demo.adapter.build_opener"), patch.dict(os.environ, {
                "BINANCE_TESTNET_API_KEY": "demo-key", "BINANCE_TESTNET_API_SECRET": "demo-secret"}, clear=True):
            handler = bot.create_read_monitor("demo", root, None, 123)
            self.assertIsInstance(handler.source, DemoSource)
            self.assertFalse(handler.monitor.config.notify)
            self.assertIsNone(handler.source.execution_config)
            with handler.monitor.store.transaction() as db:
                self.assertIsNotNone(Store.read(db, "demo_account_binding"))
                self.assertIsNone(Store.read(db, "account_binding"))
        with TemporaryDirectory() as root, patch("portfolio_margin.build_opener"), patch.dict(os.environ, {
                "BINANCE_API_KEY": "live-key", "BINANCE_API_SECRET": "live-secret",
                "BINANCE_TESTNET_API_KEY": "demo-key", "BINANCE_TESTNET_API_SECRET": "demo-secret"}, clear=True):
            bot.create_read_monitor("live", root, None, 123)
            with self.assertRaisesRegex(ValueError, "other environment"):
                bot.create_read_monitor("demo", root, None, 123)

    async def test_monitoring_env_registers_real_monitor_command(self):
        from contextlib import nullcontext
        from telegram.ext import CommandHandler
        app, builder, monitoring = Mock(), Mock(), Mock()
        app.bot_data = {}
        builder.token.return_value = builder
        builder.post_init.return_value = builder
        builder.build.return_value = app
        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "demo", "ATH_DEMO_READ_ONLY": "true", "ATH_MONITORING": "true",
                 "TELEGRAM_DEMO_BOT_TOKEN": "demo-token", "TELEGRAM_OWNER_USER_ID": "123",
                 "TELEGRAM_OWNER_CHAT_ID": "123"}, clear=True), \
             patch("sys.argv", ["bot.py"]), \
             patch.object(bot.Application, "builder", return_value=builder), \
             patch.object(bot, "get_binance_client"), \
             patch.object(bot, "create_read_monitor", return_value=monitoring) as create, \
             patch("ath.storage.executor_lock", return_value=nullcontext()):
            bot.main()
        self.assertEqual(create.call_args.args[0], "demo")
        self.assertEqual(str(create.call_args.args[1]), ".ath-demo-monitor")
        handlers = [call.args[0] for call in app.add_handler.call_args_list]
        adopt = next(h for h in handlers if isinstance(h, CommandHandler) and "adopt" in h.commands)
        self.assertEqual(adopt.callback, monitoring.command)

    async def test_default_demo_registers_adopt_aliases_before_help_fallback(self):
        from telegram.ext import CommandHandler, MessageHandler
        app = Mock()
        app.bot_data = {}
        builder = Mock()
        builder.token.return_value = builder
        builder.post_init.return_value = builder
        builder.build.return_value = app
        with patch.dict(os.environ, {"ATH_ENVIRONMENT": "demo", "ATH_DEMO_READ_ONLY": "true", "TELEGRAM_DEMO_BOT_TOKEN": "demo-token",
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
            from ath.live.telegram import TelegramMonitoring as Handler
            renderer = Handler(monitor, Mock(), Mock(), 123)
            renderer.environment = "demo"
            with patch("ath.live.telegram.now_ms", return_value=100000):
                text = renderer.status(*monitor.read_status())
                suffix = renderer.position_suffix("BTCUSDT", "LONG", Decimal("0.002"))
            self.assertIn("InitialRisk: 20.00 USDT", text)
            self.assertIn("R: 0.50", text)
            self.assertIn("Coverage: NONE", text)
            self.assertIn("Alert: SHADOW", text)
            self.assertIn("MAE/MFE", text)
            self.assertIn("SL/ATR: N/A", text)
            self.assertNotIn("Portfolio Margin: UNKNOWN", text)
            self.assertIn("InitialRisk: 20.00 USDT", suffix)
            self.assertIn("Alert: SHADOW", reply.call_args.args[0])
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
