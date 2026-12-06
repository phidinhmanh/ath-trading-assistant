import unittest
from contextlib import nullcontext
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import time
from unittest.mock import AsyncMock, patch

from telegram import Update
from telegram.error import BadRequest
from telegram.ext import Application, CommandHandler

from ath.demo import telegram as demo
from ath.demo.position_view import PAGE_SIZE, position_page
from ath.live.positions import new_position
from ath.telegram_format import (LOSS_EFFECT_ID, PNL_DIGITS, PROFIT_EFFECT_ID, mono_entities,
                                 reply_mono, reply_pnl_mono, round_display_numbers)
from demo_command_scenarios import LocalTelegram, run_commands


class DemoCommandDispatcherTests(unittest.IsolatedAsyncioTestCase):
    async def test_colored_digits_fall_back_to_plain_mono_when_unavailable(self):
        reply = AsyncMock(side_effect=[BadRequest("CUSTOM_EMOJI_STICKER_NOT_ALLOWED"), None])
        message = SimpleNamespace(chat=SimpleNamespace(type="private"), reply_text=reply)
        await reply_mono(message, "PnL -2.75 USDT · Qty 7.15")
        attempted, fallback = reply.call_args_list
        self.assertEqual(attempted.args[0].replace("\ufe0f\u20e3", ""), fallback.args[0])
        self.assertEqual([e.custom_emoji_id for e in attempted.kwargs["entities"] if e.type == "custom_emoji"],
                         [PNL_DIGITS["-"][2], PNL_DIGITS["-"][7], PNL_DIGITS["-"][5]])
        self.assertTrue(all(e.type == "code" for e in fallback.kwargs["entities"]))

    async def test_native_pnl_effect_is_signed_and_falls_back_on_rejection(self):
        reply = AsyncMock()
        message = SimpleNamespace(chat=SimpleNamespace(type="private"), reply_text=reply)
        await reply_pnl_mono(message, "PnL -2.00 USDT", "-2")
        self.assertEqual(reply.call_args.kwargs["message_effect_id"], LOSS_EFFECT_ID)
        await reply_pnl_mono(message, "PnL 0 USDT", "0")
        self.assertNotIn("message_effect_id", reply.call_args.kwargs)
        reply.side_effect = [BadRequest("MESSAGE_EFFECT_ID_INVALID"), None]
        await reply_pnl_mono(message, "PnL +2.00 USDT", "2")
        self.assertEqual(reply.call_args_list[-2].kwargs["message_effect_id"], PROFIT_EFFECT_ID)
        self.assertNotIn("message_effect_id", reply.call_args.kwargs)

    def test_mono_spans_preserve_units_ids_and_utf16_offsets(self):
        text = ("🧪 1000SHIBUSDT · PnL +1.25 USDT · 40.0% · Qty 1,234.567 · "
                "22:05 · -2E-3 · /order ath-0123456789abcdef0123-sl · https://example.org/321")
        wire = text.encode("utf-16-le")
        rendered = [wire[e.offset * 2:(e.offset + e.length) * 2].decode("utf-16-le")
                    for e in mono_entities(text)]
        self.assertEqual(rendered, ["+1.25", "40.0%", "1,234.567", "22:05",
                                    "-2E-3", "ath-0123456789abcdef0123-sl"])

    def test_display_rounding_does_not_change_segment_ids_or_command_parameters(self):
        text = ("🧪 Qty 7.157 · PnL -2.675 USDT · Giveback 40.1234%\n"
                "Segment ID: 1.1234 · 2026-12-06 15:05:11+07:00\n"
                "/sl ETHUSDT BUY 1377.1234")
        self.assertEqual(round_display_numbers(text),
                         "🧪 Qty 7.16 · PnL -2.68 USDT · Giveback 40.12%\n"
                         "Segment ID: 1.1234 · 2026-12-06 15:05:11+07:00\n"
                         "/sl ETHUSDT BUY 1377.1234")
        self.assertEqual(round_display_numbers("Risk 2E+1 USDT · Qty 1,234.567"), "Risk 20 USDT · Qty 1,234.57")

    def test_position_page_limits_output_and_clamps_removed_last_page(self):
        positions = [new_position(dict(
            symbol=f"SYMBOL{i}USDT", side="LONG", mode="BOTH", quantity="1", pnl="1"), 1000, i)
            for i in range(PAGE_SIZE + 1)]
        first, _ = position_page(positions, [], True, "fixture")
        second, _ = position_page(positions, [], True, "fixture", page=1)
        self.assertIn("Trang 1/2", first)
        self.assertIn("Trang 2/2", second)
        for p in positions:
            self.assertEqual((first + second).count(p["symbol"]), 1)
        clamped, _ = position_page(positions[:1], [], True, "fixture", page=1)
        self.assertIn(positions[0]["symbol"], clamped)
        self.assertNotIn("Trang", clamped)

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

        async def seed_monitor(monitoring, app):
            at = time.time_ns() // 1_000_000
            positions = {}
            for symbol, pnl in (("BTCUSDT", "1.5"), ("ETHUSDT", "-0.5")):
                positions[f"{symbol}:LONG"] = dict(symbol=symbol, side="LONG", mode="BOTH",
                                                      quantity="2", pnl=pnl, entry="100", mark="105")
            # BTC has a known SL; ETH has none and should be listed first.
            monitoring.monitor.apply(dict(at=at, positions=positions, orders=[
                dict(symbol="BTCUSDT", side="SELL", mode="BOTH", type="STOP_MARKET",
                     safe=True, whole=True, working="MARK_PRICE", trigger="90"),
            ], account={}, cm=False, candles={}, errors={}))

        with TemporaryDirectory() as root, patch.dict(os.environ, env, clear=True), \
             patch.object(Application, "builder", return_value=builder), \
             patch.object(Application, "run_polling", lambda app, **kwargs: apps.append(app)), \
             patch.object(demo, "executor_lock", return_value=nullcontext()), \
             patch.object(demo.DemoMonitoring, "start", new=seed_monitor), \
             patch.object(demo.DemoSource, "private", return_value=[
                 dict(symbol="BTCUSDT", side="SELL", positionSide="BOTH", orderType="STOP_MARKET",
                      closePosition=True, triggerPrice="90")
             ]) as protection, \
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
                    ("/positions", 123, "private"),
                ]
                for index, (command, user, chat_type) in enumerate(commands, 1):
                    update = Update.de_json(dict(update_id=index, message=dict(
                        message_id=index, date=int(time.time()), chat={"id": 123, "type": chat_type},
                        **{"from": {"id": user, "is_bot": False, "first_name": "Owner"}},
                        text=command, entities=[dict(type="bot_command", offset=0, length=len(command.split()[0]))],
                    )), app.bot)
                    await app.process_update(update)
                overview = transport.sent[-1]
                text = overview["text"]
                plain = text.replace("\ufe0f\u20e3", "")
                self.assertEqual(text.count("BTCUSDT"), 1)
                self.assertEqual(text.count("ETHUSDT"), 1)
                self.assertLess(text.index("ETHUSDT"), text.index("BTCUSDT"))
                self.assertIn("🟢 Tổng PnL: +1.00 USDT", plain)
                self.assertIn("🟢 PnL +1.50 USDT", plain)
                self.assertIn("🔴 PnL -0.50 USDT", plain)
                self.assertEqual(overview["message_effect_id"], PROFIT_EFFECT_ID)
                self.assertEqual({entity["type"] for entity in overview["entities"]}, {"code", "custom_emoji"})
                ids = {entity["custom_emoji_id"] for entity in overview["entities"] if entity["type"] == "custom_emoji"}
                self.assertIn(PNL_DIGITS["+"][1], ids)
                self.assertIn(PNL_DIGITS["-"][5], ids)
                buttons = [b for row in overview["reply_markup"]["inline_keyboard"] for b in row]
                detail = next(b["callback_data"] for b in buttons if b["text"] == "Chi tiết ETHUSDT LONG")
                refresh = next(b["callback_data"] for b in buttons if b["text"] == "Refresh")
                invalid_lifecycle = detail.rsplit(":", 1)[0] + ":999"
                for index, user, data in ((10, 124, detail), (11, 123, invalid_lifecycle),
                                          (12, 123, detail), (13, 123, refresh)):
                    update = Update.de_json(dict(update_id=index, callback_query=dict(
                        id=str(index), chat_instance="demo-fixture", data=data,
                        **{"from": {"id": user, "is_bot": False, "first_name": "Owner"}},
                        message=dict(message_id=4, date=int(time.time()), chat={"id": 123, "type": "private"}),
                    )), app.bot)
                    await app.process_update(update)
            self.assertEqual(len(transport.replies), 4)
            self.assertIn("100 USDT", transport.replies[0])
            self.assertIn("10000 USDT", transport.replies[1])
            self.assertIn("10000 USDT", transport.replies[2])
            self.assertEqual(len(transport.edits), 3)
            self.assertIn("/positions", transport.edits[0]["text"])
            self.assertIn("Observation Started At", transport.edits[1]["text"])
            self.assertEqual(transport.edits[2]["text"], text)
            self.assertEqual(transport.edits[2]["entities"], overview["entities"])
            self.assertNotIn("message_effect_id", transport.edits[2])
            self.assertTrue(all(edit["message_id"] == 4 for edit in transport.edits))
            self.assertEqual(transport.methods.count("answerCallbackQuery"), 3)
            protection.assert_called_once_with("um/algo/openAlgoOrders", 40)
            read.assert_not_called()
