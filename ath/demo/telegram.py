"""Owner-only Telegram façade for Demo execution and monitoring."""
import asyncio
from hashlib import sha256
import logging
import os
from pathlib import Path
import sqlite3

from telegram import Update
from telegram.ext import Application, ApplicationHandlerStop, TypeHandler

from ath.live.adapters import SourceError
from ath.command_menu import install_menu_handlers, register_command_menu
from ath.diagnostics import log_failure
from ath.live.config import Config
from ath.live.service import Monitor
from ath.live.telegram import TelegramMonitoring
from ath.live.watchdog import Heartbeat
from ath.storage import executor_lock
from .adapter import DemoSource, Rejected
from .config import DemoConfig
from .execution import Execution, IntentStore
from .protection import protection_lines, read_open_protection

LOG = logging.getLogger(__name__)
COMMANDS = {"market": ("MARKET", 3), "limit": ("LIMIT", 4),
            "tp": ("TAKE_PROFIT_MARKET", 3), "sl": ("STOP_MARKET", 3)}
POSITION_SIDE = {"BUY": "LONG", "SELL": "SHORT"}
HELP = (
    "🧪 ATH · USD-M Futures Demo\n"
    "/market BTCUSDT BUY 100 — Xem trước Market\n"
    "/limit BTCUSDT BUY 100 60000 — Xem trước Limit\n"
    "/tp BTCUSDT BUY 65000 — Xem trước TP cho vị thế BUY\n"
    "/sl BTCUSDT BUY 57000 — Xem trước SL cho vị thế BUY\n"
    "/confirm ID · /order ID · /positions · /balance · /status · /sync\n"
    "/config — Xem hoặc đổi giới hạn USDT mỗi lệnh mở\n"
    "/adopt · /release · /risk · /ack\n"
    "/intel BTCUSDT BUY — Nghiên cứu vị thế, không gửi alert mới\n"
    "Hủy lệnh hoặc đóng vị thế qua Binance Demo UI."
)


def describe(intent):
    payload = intent["payload"]
    side = "BUY" if intent["side"] == "LONG" else "SELL"
    lines = [f"DEMO | {intent['id']} | {intent['kind']} {intent['symbol']} {side}",
             f"Intent: {intent['state']} | Exchange: {intent.get('exchange_state', 'N/A')}",
             f"Lifecycle: {intent.get('materialized_lifecycle') or intent['lifecycle'] or 'FLAT'}"]
    if intent.get("child_state"):
        lines.append(f"Algo child: {intent['child_state']} | Executed: {intent.get('executed') or 'N/A'}")
    if intent["state"] in {"SUBMITTING", "UNKNOWN"}:
        lines.append("Kết quả chưa xác định. Dùng /order để đối soát.")
    if intent["state"] == "PENDING_CONFIRMATION":
        lines.append(f"Quantity: {payload.get('quantity') or intent['position_quantity']} | Mark: {intent['preview_mark']}")
        if intent["notional"] is not None:
            lines.append(f"Notional ước tính: {intent['notional']} USDT")
        if "price" in payload or "triggerPrice" in payload:
            lines.append(f"Giá: {payload.get('price', payload.get('triggerPrice'))}")
        lines.append(f"/confirm {intent['id']} · 60 giây")
    if intent.get("reason"):
        lines.append(intent["reason"])
    return "\n".join(lines)


class DemoMonitoring(TelegramMonitoring):
    def __init__(self, execution, heartbeat, chat):
        super().__init__(execution.monitor, execution.source, heartbeat, chat)
        self.execution = execution
        self.environment = "demo"
        self.notification_label = "🧪 DEMO\n"

    async def sync(self):
        async with self.sync_lock:
            await asyncio.to_thread(self.execution.refresh)
            return []  # Decisions are persisted by Monitor.

    async def poll(self):
        while True:
            try:
                await self.sync()
            except (ValueError, ArithmeticError, RuntimeError, OSError, sqlite3.Error) as exc:
                self.monitor.ready = False
                LOG.warning("Demo sync unavailable: %s", type(exc).__name__)
            await asyncio.sleep(self.monitor.config.poll)


def run(config_path: Path | None, monitor_path: Path, state: Path):
    token = os.getenv("TELEGRAM_DEMO_BOT_TOKEN")
    if not token or token == os.getenv("TELEGRAM_BOT_TOKEN"):
        raise ValueError("Configure a separate TELEGRAM_DEMO_BOT_TOKEN")
    owner, chat = (int(os.environ[k]) for k in ("TELEGRAM_OWNER_USER_ID", "TELEGRAM_OWNER_CHAT_ID"))
    if min(owner, chat) <= 0:
        raise ValueError("Demo requires Owner Private Chat")
    demo = DemoConfig.load(config_path)
    policy = Config.load(monitor_path)
    if policy.environment not in (None, "demo"):
        raise ValueError("Live monitoring policy cannot be used for Demo")
    if not policy.notify or policy.thresholds.get("missing_protection") != "CRITICAL":
        raise ValueError("Demo entry requires configured delivery and CRITICAL missing-protection policy")
    if policy.unimmr_verified or "unimmr" in policy.thresholds:
        raise ValueError("Portfolio Margin uniMMR does not apply to Demo")
    key, secret = (os.getenv(k) for k in ("BINANCE_TESTNET_API_KEY", "BINANCE_TESTNET_API_SECRET"))
    if not key or not secret:
        raise ValueError("Binance Demo credentials are missing")
    if key == os.getenv("BINANCE_API_KEY"):
        raise ValueError("Demo must use credentials distinct from Live")
    # Reject a state directory already used by the Live Monitor.
    with executor_lock("demo-trading"):
        store = IntentStore(state, sha256(key.encode()).hexdigest())
        source = DemoSource(key, secret, policy, demo)
        execution = Execution(store, source, Monitor(store, policy), demo)
        monitoring = DemoMonitoring(execution, Heartbeat(state), chat)

        async def start(app):
            resolved = await app.bot.get_chat(chat)
            if resolved.type != "private":
                raise ValueError("Demo notifications require a private chat")
            await register_command_menu(app.bot, chat, menu_names)
            await monitoring.start(app)

        async def guard(update, context):
            user, target = update.effective_user, update.effective_chat
            if not user or not target or target.type != "private" or (user.id, target.id) != (owner, chat):
                raise ApplicationHandlerStop

        async def help_command(update, context):
            await update.message.reply_text(HELP)

        async def config_command(update, context):
            args = context.args
            usage = "/config max_notional <USDT> · /config max_notional reset"
            try:
                if not args:
                    value, source = await asyncio.to_thread(execution.entry_limit)
                elif len(args) == 2 and args[0].lower() == "max_notional":
                    requested = None if args[1].lower() == "reset" else args[1]
                    value, source = await asyncio.to_thread(execution.set_entry_limit, requested, owner, chat)
                else:
                    await update.message.reply_text(usage)
                    return
                origin = "Telegram" if source == "telegram" else "cấu hình khởi động"
                await update.message.reply_text(f"DEMO · max_notional: {value} USDT/lệnh mở ({origin})\n{usage}")
            except Rejected:
                await update.message.reply_text("max_notional phải là số USDT dương hợp lệ. " + usage)
            except sqlite3.Error:
                await update.message.reply_text("Không đọc hoặc lưu được cấu hình Demo. Hãy thử lại.")

        async def execution_command(update, context):
            command = update.message.text.split()[0].split("@")[0][1:].lower()
            args = context.args
            try:
                if command in COMMANDS:
                    kind, count = COMMANDS[command]
                    if len(args) != count:
                        raise Rejected("Sai cú pháp. Xem /help")
                    amount = args[2] if command in {"market", "limit"} else None
                    price = args[-1] if command != "market" else None
                    side = POSITION_SIDE.get(args[1].upper())
                    if side is None:
                        raise Rejected("Nhập BUY hoặc SELL. Xem cú pháp tại /help")
                    intent = await asyncio.to_thread(execution.preview, kind, args[0].upper(),
                                                     side, amount, price, owner, chat)
                else:
                    if len(args) != 1:
                        raise Rejected("Cần mã intent. Xem /help")
                    operation = execution.confirm if command == "confirm" else execution.order
                    intent = await asyncio.to_thread(operation, args[0], owner, chat)
                result = describe(intent)
                if command == "order":
                    _, positions = execution.monitor.read_status()
                    position = positions.get(f"{intent['symbol']}:{intent['side']}")
                    result += ("\nPosition observation: " + (
                        f"{position['quality']} | lifecycle {position['id']} | Qty {position['row']['quantity']}"
                        if position else "N/A"
                    ))
                await update.message.reply_text(result)
            except Rejected as exc:
                await update.message.reply_text(str(exc))
            except (SourceError, sqlite3.Error, KeyError, ValueError, ArithmeticError, TypeError):
                await update.message.reply_text("Demo chưa đối soát được hoặc tham số không hợp lệ. Kiểm tra /order hoặc Binance Demo UI.")

        async def positions_command(update, context):
            _, positions = execution.monitor.read_status()
            algo = (await asyncio.to_thread(read_open_protection, key, secret)) if positions else None
            lines = []
            for p in positions.values():
                latest = p["row"]
                side = "BUY" if p["side"] == "LONG" else "SELL"
                lines.append(f"{p['symbol']} {side} | Qty {latest['quantity']} | "
                             f"Coverage {p.get('coverage', 'UNKNOWN')} | InitialRisk {p['risk'] or 'N/A'} USDT | "
                             f"{p['quality']} | {p.get('severity', 'UNKNOWN')} | "
                             f"{'Adopted' if p['adopted'] else 'Observed'}\n" +
                             "\n".join(protection_lines(algo, p["symbol"], p["side"], latest["mode"])))
            status = monitoring.status(*execution.monitor.read_status())
            body = "🧪 DEMO\n" + status + "\n\n" + ("\n\n".join(lines) or "Chưa thấy vị thế.")
            for i in range(0, len(body), 3900):
                await update.message.reply_text(body[i:i+3900])

        async def balance_command(update, context):
            with store.transaction() as db:
                cached = store.read(db, "account_snapshot", {})
            account = cached.get("data", {})
            await update.message.reply_text(f"🧪 DEMO | Số dư khả dụng: {account.get('availableBalance', 'N/A')} USDT\n"
                                            + monitoring.status(*execution.monitor.read_status()))

        async def report_error(update, context):
            log_failure(LOG, context.error, operation="demo_telegram_handler", environment="demo")

        app = (Application.builder().token(token).post_init(start)
               .post_stop(monitoring.stop).post_shutdown(monitoring.stop).build())
        app.add_handler(TypeHandler(Update, guard), group=-1)
        app.add_error_handler(report_error)
        menu_names = install_menu_handlers(app, (
            (("help", "start"), help_command),
            ((*COMMANDS, "confirm", "order"), execution_command),
            (("config",), config_command),
            (("positions",), positions_command), (("balance",), balance_command),
            (("status", "sync", "adopt", "adpot", "adpto", "release", "risk", "ack", "intel"), monitoring.command),
        ))
        app.run_polling(allowed_updates=["message"])
