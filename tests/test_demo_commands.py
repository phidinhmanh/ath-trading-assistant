import unittest
from contextlib import nullcontext
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from telegram import Update
from telegram.ext import Application, CommandHandler

from ath.demo import telegram as demo
from demo_command_scenarios import LocalTelegram, run_commands


class DemoCommandDispatcherTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_only_commands_through_real_dispatcher(self):
        report = await run_commands()
        failures = [r for r in report["cases"] if r["status"] != "PASS"]
        self.assertEqual(failures, [])
        self.assertGreaterEqual(report["pass_count"], 30)

    async def test_demo_config_dispatch_accepts_owner_only(self):
        transport = LocalTelegram()
        builder = Application.builder().request(transport)
        env = {key: val for key, val in os.environ.items()
               if not key.startswith(("ATH_DEMO_", "TELEGRAM_", "BINANCE_"))}
        env.update(TELEGRAM_DEMO_BOT_TOKEN="123:fake", TELEGRAM_OWNER_USER_ID="123",
                   TELEGRAM_OWNER_CHAT_ID="123", BINANCE_TESTNET_API_KEY="key",
                   BINANCE_TESTNET_API_SECRET="secret")
        apps = []
        with TemporaryDirectory() as root, patch.dict(os.environ, env, clear=True), \
             patch.object(Application, "builder", return_value=builder), \
             patch.object(Application, "run_polling", lambda app, **kwargs: apps.append(app)), \
             patch.object(demo, "executor_lock", return_value=nullcontext()), \
             patch.object(demo.DemoMonitoring, "start"), \
             patch.object(demo.DemoSource, "read", side_effect=AssertionError("No Binance calls")) as read:
            policy = Path(__file__).resolve().parents[1] / "config" / "monitor-demo-research.json"
            demo.run(None, policy, Path(root))
            app = apps[0]
            async with app:
                await app.post_init(app)
                menu, = transport.menus
                advertised = {entry["command"] for entry in menu["commands"]}
                registered = {name for group in app.handlers.values()
                              for handler in group if isinstance(handler, CommandHandler)
                              for name in handler.commands}
                self.assertEqual(advertised, registered)
                self.assertTrue({"config", "market", "limit", "tp", "sl", "confirm", "order"} <= advertised)
                self.assertEqual(menu["scope"], {"type": "chat", "chat_id": 123})
                commands = [
                    ("/config max_notional 99999", 124, "private"),
                    ("/config max_notional 99999", 123, "group"),
                    ("/config", 123, "private"),
                    ("/config max_notional 10000", 123, "private"),
                    ("/config", 123, "private"),
                ]
                for index, (command, user, chat_type) in enumerate(commands, 1):
                    update = Update.de_json(dict(update_id=index, message=dict(
                        message_id=index, date=int(time.time()), chat={"id": 123, "type": chat_type},
                        **{"from": {"id": user, "is_bot": False, "first_name": "Owner"}},
                        text=command, entities=[dict(type="bot_command", offset=0, length=7)],
                    )), app.bot)
                    await app.process_update(update)
            self.assertEqual(len(transport.replies), 3)
            self.assertIn("100 USDT", transport.replies[0])
            self.assertIn("10000 USDT", transport.replies[1])
            self.assertIn("10000 USDT", transport.replies[2])
            read.assert_not_called()
