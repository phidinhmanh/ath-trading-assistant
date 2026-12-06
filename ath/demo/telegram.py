"""Owner-only Telegram façade for Demo execution and monitoring."""
import asyncio
from hashlib import sha256
import logging
import os
from pathlib import Path
import sqlite3
import time

from telegram import InlineKeyboardMarkup, Message, Update
from telegram.error import BadRequest
from telegram.ext import Application, ApplicationHandlerStop, CallbackQueryHandler, TypeHandler

from ath.live.adapters import SourceError
from ath.telegram_format import edit_mono, reply_mono, reply_pnl_mono
from ath.command_menu import install_menu_handlers, register_command_menu
from ath.diagnostics import log_failure
from ath.live.config import Config
from ath.live.service import Monitor
from ath.live.telegram import TelegramMonitoring, now_ms
from ath.live.watchdog import Heartbeat
from ath.storage import executor_lock
from .adapter import DemoSource, Rejected
from .config import DemoConfig
from .execution import Execution, IntentStore, positive
from .position_view import (button, position_detail, position_page, protection_comparison,
                            sorted_positions, verified_total_pnl)

LOG = logging.getLogger(__name__)
COMMANDS = {"market": ("MARKET", 3), "limit": ("LIMIT", 4),
            "tp": ("TAKE_PROFIT_MARKET", 3), "sl": ("STOP_MARKET", 3)}
POSITION_SIDE = {"BUY": "LONG", "SELL": "SHORT", "LONG": "LONG", "SHORT": "SHORT"}
HELP = (
    "🧪 ATH · USD-M Futures Demo\n"
    "/market BTCUSDT BUY 100 — Xem trước Market\n"
    "/limit BTCUSDT BUY 100 60000 — Xem trước Limit\n"
    "Thêm TP=PRICE SL=PRICE ở cuối /market hoặc /limit để tạo Trade Plan.\n"
    "/tp BTCUSDT BUY 65000 — Xem trước TP cho vị thế BUY\n"
    "/sl BTCUSDT BUY 57000 — Xem trước SL cho vị thế BUY\n"
    "/edit BTCUSDT LONG SL=57000 — Xem trước mức bảo vệ\n"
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
    if "plan" in intent:
        plan = intent["plan"]
        lines.append(f"Trade Plan: {plan['state']} · SL {plan['prices']['SL']} · TP {plan['prices']['TP']}")
        if plan.get("reason"):
            lines.append(plan["reason"])
        if plan["state"] == "PARTIAL_ENTRY":
            lines.append("Phần Entry còn treo phải khớp hết hoặc được hủy trên Binance Demo trước khi đặt SL/TP.")
    if intent["state"] in {"SUBMITTING", "UNKNOWN"}:
        lines.append("Kết quả chưa xác định. Dùng /order để đối soát.")
    if intent["state"] == "PENDING_CONFIRMATION":
        lines.append("Bản xem trước · chưa gửi lệnh lên Binance.")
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
            await asyncio.to_thread(self.execution.sync_trade_plans)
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
        view_session = execution.session[:12]
        protection_cache = (None, 0.0, None)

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
            await reply_mono(update.message, HELP)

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
                    await reply_mono(update.message, usage)
                    return
                origin = "Telegram" if source == "telegram" else "cấu hình khởi động"
                await reply_mono(update.message, f"DEMO · max_notional: {value} USDT/lệnh mở ({origin})\n{usage}")
            except Rejected:
                await reply_mono(update.message, "max_notional phải là số USDT dương hợp lệ. " + usage)
            except sqlite3.Error:
                await reply_mono(update.message, "Không đọc hoặc lưu được cấu hình Demo. Hãy thử lại.")

        async def execution_command(update, context):
            command = update.message.text.split()[0].split("@")[0][1:].lower()
            args = context.args
            try:
                if command in COMMANDS:
                    kind, count = COMMANDS[command]
                    protection = None
                    if command in {"market", "limit"} and len(args) == count + 2:
                        protection = {}
                        for token in args[count:]:
                            name, sep, value = token.partition("=")
                            name = name.upper()
                            if not sep or not value or name not in {"SL", "TP"} or name in protection:
                                raise Rejected("Dùng TP=PRICE SL=PRICE, mỗi giá một lần.")
                            protection[name] = value
                    elif len(args) != count:
                        raise Rejected("Sai cú pháp. Xem /help")
                    amount = args[2] if command in {"market", "limit"} else None
                    price = args[count - 1] if command != "market" else None
                    side = POSITION_SIDE.get(args[1].upper())
                    if side is None:
                        raise Rejected("Nhập BUY hoặc SELL. Xem cú pháp tại /help")
                    intent = await asyncio.to_thread(execution.preview, kind, args[0].upper(),
                                                     side, amount, price, owner, chat, protection=protection)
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
                await reply_mono(update.message, result)
            except Rejected as exc:
                if command in {"tp", "sl"} and "Conflicting or unverified protective Algo order" in str(exc):
                    try:
                        proposed = positive(price, command)
                    except Rejected as invalid:
                        await reply_mono(update.message, str(invalid))
                        return
                    await compare_protection(update.message, args[0].upper(), side,
                                             {command.upper(): proposed})
                    return
                await reply_mono(update.message, str(exc))
            except (SourceError, sqlite3.Error, KeyError, ValueError, ArithmeticError, TypeError):
                await reply_mono(update.message, "Demo chưa đối soát được hoặc tham số không hợp lệ. Kiểm tra /order hoặc Binance Demo UI.")

        def snapshot_fresh(status):
            return (monitoring.monitor.ready and status.get("source_ok")
                    and status.get("last_success") == status.get("at")
                    and -5000 <= now_ms() - status.get("at", 0) <= policy.stale * 1000)

        def read_positions_view():
            nonlocal protection_cache
            with execution.lock:
                status, positions = execution.monitor.read_status()
                fresh = snapshot_fresh(status)
                algo = None
                if positions and fresh:
                    cached_at, read_at, cached = protection_cache
                    now = time.monotonic()
                    if cached_at == status.get("at") and now - read_at < 5:
                        algo = cached
                    else:
                        try:
                            algo = source.private("um/algo/openAlgoOrders", 40)
                        except (SourceError, KeyError, ValueError, ArithmeticError, TypeError):
                            pass
                        protection_cache = (status.get("at"), now, algo)
                return sorted_positions(positions), fresh, algo

        async def render_positions(page=0):
            positions, fresh, algo = await asyncio.to_thread(read_positions_view)
            return position_page(positions, algo, fresh, view_session, page)

        async def edit_view(query, text, markup):
            try:
                await edit_mono(query, text, reply_markup=markup)
            except BadRequest as exc:
                if "message is not modified" not in str(exc).lower():
                    raise

        async def positions_command(update, context):
            positions, fresh, algo = await asyncio.to_thread(read_positions_view)
            text, markup = position_page(positions, algo, fresh, view_session)
            await reply_pnl_mono(update.message, text, verified_total_pnl(positions, fresh), reply_markup=markup)

        async def compare_protection(message, symbol, side, targets):
            positions, fresh, orders = await asyncio.to_thread(read_positions_view)
            p = next((p for p in positions if p["symbol"] == symbol and p["side"] == side), None)
            if not fresh or not p or p["quality"] != "VALID":
                await reply_mono(message, "Chưa xác minh được vòng đời vị thế. Mở lại /positions.")
                return
            await reply_mono(message, protection_comparison(p, orders, targets))

        async def edit_command(update, context):
            args = context.args
            if len(args) not in (3, 4) or args[1].upper() not in POSITION_SIDE:
                await reply_mono(update.message, "Dùng /edit SYMBOL LONG|SHORT TP=PRICE hoặc SL=PRICE.")
                return
            symbol, side = args[0].upper(), POSITION_SIDE[args[1].upper()]
            targets = {}
            try:
                for token in args[2:]:
                    name, sep, price = token.partition("=")
                    name = name.upper()
                    if not sep or name not in {"SL", "TP"} or name in targets:
                        raise Rejected("Dùng TP=PRICE hoặc SL=PRICE, mỗi giá một lần.")
                    targets[name] = positive(price, name)
                if len(targets) == 2:
                    await compare_protection(update.message, symbol, side, targets)
                    return
                name, price = next(iter(targets.items()))
                kind = "STOP_MARKET" if name == "SL" else "TAKE_PROFIT_MARKET"
                intent = await asyncio.to_thread(execution.preview, kind, args[0].upper(),
                                                 side, None, format(price, "f"), owner, chat)
                await reply_mono(update.message, describe(intent))
            except Rejected as exc:
                if "Conflicting or unverified protective Algo order" in str(exc):
                    await compare_protection(update.message, symbol, side, targets)
                    return
                await reply_mono(update.message, str(exc) + "\nNếu đã có lệnh tương ứng, thay qua Binance Demo UI.")
            except (SourceError, sqlite3.Error, KeyError, ValueError, ArithmeticError, TypeError):
                await reply_mono(update.message, "Chưa xác minh được TP/SL trên Binance Demo.")

        async def position_callback(update, context):
            query = update.callback_query
            if not isinstance(query.message, Message) or (update.effective_user.id, query.message.chat_id) != (owner, chat):
                return
            _, session, action, page_value, *params = query.data.split(":")
            if session != view_session:
                await query.answer("Màn hình đã cũ. Mở lại /positions.")
                return
            page = int(page_value)
            await query.answer()
            if action == "page" and not params:
                await edit_view(query, *await render_positions(page))
                return
            back = InlineKeyboardMarkup([[button("‹ Vị thế", view_session, "page", page)]])
            if action in {"market", "limit"} and not params:
                template = "/market SYMBOL LONG NOTIONAL" if action == "market" else "/limit SYMBOL LONG NOTIONAL PRICE"
                await edit_view(query, f"DEMO · {template}\nChiều: LONG/SHORT hoặc BUY/SELL. Lệnh cần /confirm.", back)
                return
            if len(params) != 1 or not params[0].isascii() or not params[0].isdigit():
                return
            status, positions = await asyncio.to_thread(execution.monitor.read_status)
            p = next((position for position in positions.values() if str(position["id"]) == params[0]), None)
            if not p:
                await edit_view(query, "Vòng đời vị thế đã thay đổi. Mở lại /positions.", back)
                return
            fresh = snapshot_fresh(status) and p["quality"] == "VALID"
            if action == "detail":
                await edit_view(query, position_detail(p, policy.zone, fresh), back)
            elif action in {"adopt", "release"}:
                try:
                    await asyncio.to_thread(execution.monitor.mutate_position, action, p["symbol"], p["side"],
                                            owner, now_ms(), expected_lifecycle=p["id"])
                except ValueError as exc:
                    await edit_view(query, str(exc), back)
                    return
                await edit_view(query, *await render_positions(page))
            elif action == "edit":
                if not fresh or p["symbol"] not in demo.symbols:
                    await edit_view(query, "Vị thế chưa đối soát hoặc ngoài phạm vi Demo. Mở lại /positions.", back)
                    return
                target = f"{p['symbol']} {p['side']}"
                await edit_view(query, f"/edit {target} TP=PRICE hoặc SL=PRICE\n"
                                      "Dùng các lệnh này khi chưa có TP/SL tương ứng. "
                                      "Thay lệnh đang mở qua Binance Demo UI.", back)

        async def balance_command(update, context):
            with store.transaction() as db:
                cached = store.read(db, "account_snapshot", {})
            account = cached.get("data", {})
            await reply_mono(update.message, f"🧪 DEMO | Số dư khả dụng: {account.get('availableBalance', 'N/A')} USDT\n"
                                            + monitoring.status(*execution.monitor.read_status()))

        async def report_error(update, context):
            log_failure(LOG, context.error, operation="demo_telegram_handler", environment="demo")

        app = (Application.builder().token(token).post_init(start)
               .post_stop(monitoring.stop).post_shutdown(monitoring.stop).build())
        app.add_handler(TypeHandler(Update, guard), group=-1)
        app.add_handler(CallbackQueryHandler(
            position_callback, pattern=r"^demo:[0-9a-f]{12}:(?:market|limit|page|detail|adopt|release|edit):[0-9]{1,6}(?::[0-9]{1,20})?$"))
        app.add_error_handler(report_error)
        menu_names = install_menu_handlers(app, (
            (("help", "start"), help_command),
            ((*COMMANDS, "confirm", "order"), execution_command),
            (("config",), config_command),
            (("edit",), edit_command),
            (("positions",), positions_command), (("balance",), balance_command),
            (("status", "sync", "adopt", "adpot", "adpto", "release", "risk", "ack", "intel"), monitoring.command),
        ))
        app.run_polling(allowed_updates=["message", "callback_query"])
