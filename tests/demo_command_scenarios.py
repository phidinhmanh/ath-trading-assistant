"""Exercise registered Telegram handlers without polling or exchange writes.

--live-read uses real Binance Demo GETs; Telegram updates/replies stay local.
Reports contain contracts/results, never raw account replies or credentials.
"""
import argparse
import asyncio
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from telegram import Update
from telegram.ext import Application
from telegram.request import BaseRequest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot
from ath.live.config import Config
from ath.live.service import Monitor
from ath.live.store import Store
from ath.live.telegram import TelegramMonitoring
from ath.live.intelligence.engine import read_health, read_summary



class LocalTelegram(BaseRequest):
    def __init__(self):
        self.replies, self.methods = [], []
        self.menus = []
        self.sent, self.edits = [], []

    @property
    def read_timeout(self):
        return 5

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    async def do_request(self, url, method, request_data=None, **kwargs):
        operation = url.rsplit("/", 1)[-1]
        self.methods.append(operation)
        params = request_data.parameters if request_data else {}
        if operation == "getMe":
            result = dict(id=987654321, is_bot=True, first_name="ATH acceptance", username="ath_acceptance_bot")
        elif operation == "getChat":
            result = dict(id=int(params["chat_id"]), type="private", first_name="Acceptance owner",
                          accent_color_id=0, max_reaction_count=0,
                          accepted_gift_types=dict(unlimited_gifts=False, limited_gifts=False,
                                                   unique_gifts=False, premium_subscription=False,
                                                   gifts_from_channels=False))
        elif operation == "setMyCommands":
            self.menus.append(params)
            result = True
        elif operation == "answerCallbackQuery":
            result = True
        elif operation == "editMessageText":
            self.edits.append(params)
            result = True
        elif operation == "sendMessage":
            self.sent.append(params)
            text = params["text"]
            self.replies.append(text)
            result = dict(message_id=len(self.replies), date=int(time.time()),
                          chat={"id": int(params["chat_id"]), "type": "private"}, text=text)
        else:
            raise AssertionError("Acceptance runner forbids Telegram operation: " + operation)
        return 200, json.dumps({"ok": True, "result": result}).encode()


class SyntheticSource:
    def __init__(self):
        self.submit = Mock(side_effect=AssertionError("Exchange writes are forbidden"))
        self.calls = 0

    def collect(self, anchors):
        from test_intelligence import frame
        self.calls += 1
        at = time.time_ns() // 1000000 + self.calls
        snap = frame(at, close="50000")
        snap["positions"]["BTCUSDT:LONG"].update(quantity="0.002", pnl="10")
        snap["orders"] = [dict(symbol="BTCUSDT", side="SELL", mode="BOTH", type="STOP_MARKET",
                               safe=True, whole=True, remaining=None, working="MARK_PRICE", trigger="49000")]
        return snap


class SyntheticClient:
    def __init__(self):
        self.create_order = Mock(side_effect=AssertionError("Exchange writes are forbidden"))
        self.last_request_url = None

    def fetch_positions(self):
        return [dict(symbol="BTC/USDT:USDT", contracts="0.002", unrealizedPnl="10", info=dict(
            positionAmt="0.002", positionSide="BOTH", entryPrice="45000", markPrice="50000",
            unRealizedProfit="10", leverage="20", notional="100", liquidationPrice="42000"))]

    def fetch_balance(self):
        return {"free": {"USDT": 1000}}

    def fetch_ticker(self, symbol):
        self.last_request_url = ("https://demo-fapi.binance.com/fapi/v1/ticker/24hr" if ":USDT" in symbol
                                 else "https://demo-api.binance.com/api/v3/ticker/24hr")
        return {"last": 50000}


def require(condition, explanation):
    if not condition:
        raise AssertionError(explanation)


async def run_commands(*, live_read=False):
    results, captured = [], {}
    transport = LocalTelegram()
    builder = Application.builder().request(transport).get_updates_request(LocalTelegram())
    original_factory = bot.create_read_monitor
    client = bot.get_binance_client() if live_read else SyntheticClient()
    client.create_order = Mock(side_effect=AssertionError("Exchange writes are forbidden"))
    if live_read:
        original_fetch = client.fetch
        def get_only_fetch(url, method="GET", *args, **kwargs):
            require(method == "GET", "Only CCXT GET requests are allowed in live-read acceptance")
            return original_fetch(url, method, *args, **kwargs)
        client.fetch = get_only_fetch
    with TemporaryDirectory(prefix="ath-command-acceptance-") as root, ExitStack() as scope:
        policy = ROOT / "config/monitor-demo-research.json"
        def factory(environment, state, config_path, chat):
            if live_read:
                handler = original_factory(environment, state, config_path, chat)
                handler.source.submit = Mock(side_effect=AssertionError("Exchange writes are forbidden"))
                original_open = handler.source._open
                def get_only(request, *args, **kwargs):
                    require(request.get_method() == "GET", "Only Demo GET requests are allowed")
                    return original_open(request, *args, **kwargs)
                handler.source._open = get_only
            else:
                handler = TelegramMonitoring(Monitor(Store(root), Config.load(policy)), SyntheticSource(), Mock(), chat)
                handler.environment = "demo"
            captured["monitoring"] = handler
            return handler

        env = dict(ATH_ENVIRONMENT="", ATH_MONITORING="true", ATH_MONITOR_CONFIG=str(policy),
                   ATH_MONITOR_STATE=root, TELEGRAM_DEMO_BOT_TOKEN="123456:acceptance-fixture-token",
                   TELEGRAM_OWNER_USER_ID="12345678", TELEGRAM_OWNER_CHAT_ID="12345678")
        scope.enter_context(patch.dict(os.environ, env))
        def capture_app(app, **kwargs):
            captured["app"] = app
        protections = [dict(symbol="BTCUSDT", side="SELL", positionSide="BOTH", orderType=kind,
                            closePosition=True, triggerPrice=price, algoStatus="NEW")
                       for kind, price in (("STOP_MARKET", "49000"), ("TAKE_PROFIT_MARKET", "55000"))]
        with patch.dict(os.environ, env), patch("sys.argv", ["bot.py"]), \
             patch.object(Application, "builder", return_value=builder), \
             patch.object(Application, "run_polling", capture_app), \
             patch.object(bot, "get_binance_client", return_value=client), \
             patch.object(bot, "create_read_monitor", side_effect=factory):
            bot.main()
        app, monitoring = captured["app"], captured["monitoring"]
        await app.initialize()
        update_id = 0

        async def dispatch(command, *, user=12345678, chat_type="private"):
            nonlocal update_id
            update_id += 1
            length = len(command.split()[0])
            update = Update.de_json(dict(update_id=update_id, message=dict(message_id=update_id,
                date=int(time.time()), chat={"id": 12345678, "type": chat_type},
                **{"from": {"id": user, "is_bot": False, "first_name": "Acceptance owner"}},
                text=command, entities=[dict(type="bot_command", offset=0, length=length)])), app.bot)
            start = len(transport.replies)
            await app.process_update(update)
            return "\n".join(transport.replies[start:])

        async def check(ident, command, assertion, **dispatch_args):
            begin = time.perf_counter()
            try:
                text = await dispatch(command, **dispatch_args)
                assertion(text)
                result = dict(id=ident, command=command.split()[0], status="PASS")
            except Exception as exc:
                result = dict(id=ident, command=command.split()[0], status="FAIL", error_type=type(exc).__name__)
                if isinstance(exc, AssertionError):
                    result["reason"] = str(exc)
            result["duration_ms"] = round((time.perf_counter() - begin) * 1000, 2)
            results.append(result)

        try:
            await check("CMD_START", "/start", lambda t: require("/intel" in t and "Monitoring: đã bật" in t, "Start must show Monitoring commands"))
            await check("CMD_HELP", "/help", lambda t: require("/adopt" in t and "Build:" in t, "Help must identify build and adopt"))
            await check("AUTH_NON_OWNER", "/status", lambda t: require(not t, "Non-owner must receive no account response"), user=99999999)
            await check("AUTH_GROUP", "/status", lambda t: require(not t, "Group must receive no account response"), chat_type="group")
            await check("CMD_SYNC", "/sync", lambda t: require("Đã đối soát" in t and "Nguồn lỗi: không" in t, "Demo sync must reconcile successfully"))
            await check("CMD_BALANCE", "/balance", lambda t: require("USDT" in t and "Không đọc được" not in t, "Balance must read actual available balance"))
            if live_read:
                await check("CMD_POSITIONS", "/positions", lambda t: require("TP:" in t and "SL:" in t, "Position cards must show TP and SL"))
            else:
                with patch.object(bot, "read_open_protection", return_value=protections):
                    await check("CMD_POSITIONS", "/positions", lambda t: require("TP:" in t and "SL:" in t, "Position cards must show TP and SL"))
            await check("CMD_PNL", "/livepnl", lambda t: require("PnL" in t and "Không đọc được" not in t, "PnL command must return position PnL"))
            await check("CMD_PRICE_FUTURES", "/get_current_price BTCUSDT", lambda t: require(
                urlsplit(client.last_request_url or "").hostname == "demo-fapi.binance.com" and "Error:" not in t,
                "Price command must use Futures Demo rather than Spot Demo"))
            _, positions = monitoring.monitor.read_status()
            if not positions:
                results.append(dict(id="POSITION_COMMANDS", status="BLOCKED", reason="No reconciled Demo position available"))
            else:
                p = next(iter(positions.values()))
                symbol, side = p["symbol"], "BUY" if p["side"] == "LONG" else "SELL"
                await check("CMD_ADOPT", f"/adopt {symbol} {side} 20", lambda t: require("Đã tiếp quản" in t and "20.00 USDT" in t, "Adopt must persist InitialRisk 20 USDT"))
                for alias in ("adpot", "adpto"):
                    await check("CMD_"+alias.upper(), f"/{alias} {symbol} {side} 20", lambda t: require("Đã tiếp quản" in t, "Adopt alias must not fall back to help"))
                await check("CMD_STATUS", "/status", lambda t: require("InitialRisk: 20.00 USDT" in t and "MAE/MFE" in t and "INTEL: RESEARCH" in t, "Status must show adopted risk and algorithm results"))
                await check("CMD_INTEL_SIDE", f"/intel {symbol} {side}", lambda t: require("ATR14 4h" in t and "CUSUM:" in t and "Bắt đầu quan sát:" in t, "Intel must show five timeframes and human-readable time"))
                await check("CMD_INTEL_AUTO", f"/intel {symbol}", lambda t: require("INTEL: RESEARCH" in t and "vòng đời" in t, "Intel must resolve a single side"))
                await check("CMD_RISK", f"/risk {symbol} {side} 25", lambda t: require("25.00 USDT" in t, "Risk command must update the local baseline"))
                await check("CMD_RELEASE", f"/release {symbol} {side}", lambda t: require("Đang theo dõi" in t, "Release must keep observation instead of closing position"))
                await check("RISK_AFTER_RELEASE", f"/risk {symbol} {side} 20", lambda t: require("Cần adopt" in t, "Risk mutation must require adoption"))
                await check("INTEL_INVALID_SIDE", f"/intel {symbol} BAD", lambda t: require("Side phải" in t, "Invalid side must be rejected"))
                await check("ADOPT_INVALID_RISK", f"/adopt {symbol} {side} -1", lambda t: require("Risk must be positive" in t, "Negative risk must be rejected"))
                await check("INTEL_UNKNOWN_POSITION", "/intel UNKNOWNUSDT BUY", lambda t: require("Không có vị thế" in t, "No lifecycle must not create research state"))
                await check("READOPT_BEFORE_RESTART", f"/adopt {symbol} {side} 20", lambda t: require("Đã tiếp quản" in t, "Readopt before restart"))
                monitoring.monitor = Monitor(Store(root), monitoring.monitor.config)
                await check("SYNC_AFTER_MONITOR_RESTART", "/sync", lambda t: require("Đã đối soát" in t and "InitialRisk: 20.00 USDT" in t, "SQLite lifecycle and risk must survive Monitor recreation"))
                for _ in range(2):
                    await dispatch("/sync")
                health = read_health(monitoring.monitor.store, monitoring.monitor.config.intelligence)
                require(health.get("position_count", 0) > 0, "Research health must be persisted")
                def verify_warmup(text):
                    require("ATR14 1m" in text and "ATR14 4h" in text and "Research errors:" not in text,
                            "Multiframe research must load without source errors")
                    position = monitoring.monitor.read_status()[1][f"{symbol}:{p['side']}"]
                    summary = read_summary(monitoring.monitor.store, position, monitoring.monitor.config.intelligence)
                    require(all(item["quality"] == "VALID" for item in summary.get("atr", {}).values())
                            and len(summary.get("atr", {})) == 5, "All five ATR timeframes must be VALID after warmup")
                await check("CMD_INTEL_AFTER_WARMUP", f"/intel {symbol} {side}", verify_warmup)
            await check("CMD_ACK_UNKNOWN", "/ack unknown-acceptance-id", lambda t: require("UNKNOWN_ID" in t, "Unknown ACK must not acknowledge another alert"))
            for command in ("/market BTCUSDT BUY 100", "/limit BTCUSDT BUY 100 40000", "/tp BTCUSDT BUY 55000",
                            "/sl BTCUSDT BUY 49000", "/confirm acceptance-id", "/order acceptance-id"):
                await check("READ_ONLY_"+command.split()[0][1:].upper(), command,
                            lambda t: require("chỉ đọc" in t, "Read-only bot must never execute a trading command"))
            require(client.create_order.call_count == 0, "CCXT create_order must not be called")
            require(monitoring.source.submit.call_count == 0, "Demo submit must not be called")
            require("getUpdates" not in transport.methods, "Acceptance runner must not start Telegram polling")
            results.append(dict(id="NO_WRITES_NO_POLLING", status="PASS"))
        finally:
            await app.shutdown()
    return dict(mode="real-demo-get/local-telegram-dispatch" if live_read else "synthetic/local-telegram-dispatch",
                generated_at=datetime.now(timezone.utc).isoformat(), cases=results,
                pass_count=sum(r["status"] == "PASS" for r in results),
                fail_count=sum(r["status"] == "FAIL" for r in results),
                blocked_count=sum(r["status"] == "BLOCKED" for r in results),
                telegram_end_to_end="NOT_RUN", exchange_writes=0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-read", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    report = asyncio.run(run_commands(live_read=args.live_read))
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    output = {k: report[k] for k in ("mode", "pass_count", "fail_count", "blocked_count", "telegram_end_to_end", "exchange_writes")} if args.quiet else report
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return int(bool(report["fail_count"] or report["blocked_count"]))


if __name__ == "__main__":
    raise SystemExit(main())
