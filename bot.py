"""ATH Telegram entry point. Modified for ATH in 2026; see NOTICE and LICENSE.

Read-only queries by default; Demo execution has a separate adapter and state.
"""
import os
import argparse
import asyncio
import logging
from decimal import Decimal
from pathlib import Path
import ccxt
from telegram import Update
from telegram.error import Conflict
from telegram.ext import (Application, ApplicationHandlerStop, TypeHandler,
                          CommandHandler, MessageHandler, ContextTypes, filters)
from dotenv import load_dotenv
from ath.command_menu import register_command_menu
from ath.diagnostics import log_failure
from ath.demo.protection import read_open_protection, protection_lines
from portfolio_margin import PortfolioMarginReader, Position, positive_field

load_dotenv()
BINANCE_TESTNET_API_KEY = os.getenv("BINANCE_TESTNET_API_KEY")
BINANCE_TESTNET_API_SECRET = os.getenv("BINANCE_TESTNET_API_SECRET")
BINANCE_MAINNET_API_KEY = os.getenv("BINANCE_API_KEY")
BINANCE_MAINNET_API_SECRET = os.getenv("BINANCE_API_SECRET")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)
client = None


def get_binance_client():
    """Create the read-only Demo client; Live uses PortfolioMarginReader."""
    exchange = ccxt.binance({
        "apiKey": BINANCE_TESTNET_API_KEY,
        "secret": BINANCE_TESTNET_API_SECRET,
        "enableRateLimit": True,
        "options": {"defaultType": "future", "adjustForTimeDifference": True},
    })
    exchange.enable_demo_trading(True)
    exchange.options["warnOnFetchOpenOrdersWithoutSymbol"] = False
    return exchange


async def get_positions():
    rows = await asyncio.to_thread(client.fetch_positions)
    return [row for row in rows if Decimal(str(row['contracts'])) != 0]


async def get_balance(asset="USDT"):
    balance = await asyncio.to_thread(client.fetch_balance)
    return balance["free"].get(asset, 0)


def normalize_symbol(sym):
    return sym.replace("/", "").split(":")[0].upper()


async def positions(update: Update, context: ContextTypes.DEFAULT_TYPE, *, monitoring=None):
    rows = await get_positions()
    title = f"📊 <b>Vị thế đang mở · {len(rows)}</b>\n<i>TESTNET · Futures Demo</i>"
    if not rows:
        await update.message.reply_text(title + "\n\n📭 Không có vị thế mở.", parse_mode="HTML")
        return
    algo = await asyncio.to_thread(read_open_protection, BINANCE_TESTNET_API_KEY, BINANCE_TESTNET_API_SECRET)
    chunk = title
    for row in rows:
        info = row["info"]
        amount = Decimal(info["positionAmt"])
        position = Position(
            symbol=normalize_symbol(row["symbol"]),
            side="LONG" if amount > 0 else "SHORT",
            quantity=abs(amount),
            unrealized_pnl=Decimal(info.get("unRealizedProfit") or str(row["unrealizedPnl"])),
            entry_price=positive_field(info, "entryPrice"),
            mark_price=positive_field(info, "markPrice"),
            notional=Decimal(info["notional"]) if info.get("notional") else None,
            leverage=positive_field(info, "leverage") or positive_field(row, "leverage"),
            liquidation_price=positive_field(info, "liquidationPrice"),
            opened_at_ms=int(positive_field(info, "openTime") or 0) or None,
        )
        block = position.detail() + "\n" + "\n".join(
            protection_lines(algo, position.symbol, position.side, info.get("positionSide", "BOTH"))
        )
        if monitoring:
            block += monitoring.position_suffix(position.symbol, position.side, position.quantity)
        if len(chunk) + len(block) + 2 > 3900:
            await update.message.reply_text(chunk, parse_mode="HTML")
            chunk = title
        chunk += "\n\n" + block
    await update.message.reply_text(chunk, parse_mode="HTML")


async def live_pnl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pos = await get_positions()
    if not pos:
        await update.message.reply_text("📭 No open positions.")
        return
    msg = ""
    for p in pos:
        pnl = float(p.get("unrealizedPnl", 0))
        msg += f"{normalize_symbol(p['symbol'])}: PnL {pnl:.2f} USDT\n"
    await update.message.reply_text(f"💰 Live PnL:\n{msg}")


async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bal = await get_balance()
    await update.message.reply_text(f"💵 Wallet Balance: {bal} USDT")


async def get_current_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if len(context.args) != 1:
        await update.message.reply_text("❌ Usage: /get_current_price SYMBOL (e.g., /get_current_price ETHUSDT)")
        return

    import re
    symbol_input = normalize_symbol(context.args[0])
    if not re.fullmatch(r"[A-Z0-9]{1,16}USDT", symbol_input):
        await update.message.reply_text("Dùng symbol Futures USDT, ví dụ /get_current_price BTCUSDT")
        return
    symbol_ccxt = f"{symbol_input[:-4]}/USDT:USDT"

    try:
        ticker = await asyncio.to_thread(client.fetch_ticker, symbol_ccxt)
        ltp = ticker['last']
        await update.message.reply_text(f"📈 {symbol_ccxt} = **${ltp:,.2f}**", parse_mode="Markdown")
    except Exception as error:
        log_failure(logger, error, operation="/get_current_price", environment="demo")
        await update.message.reply_text("Không đọc được giá Futures Demo lúc này.")


async def require_owner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    if (user is None or chat is None or chat.type != "private"
            or str(user.id) != os.getenv("TELEGRAM_OWNER_USER_ID")
            or str(chat.id) != os.getenv("TELEGRAM_OWNER_CHAT_ID")):
        raise ApplicationHandlerStop


async def report_read_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    if isinstance(context.error, Conflict):
        reason = ("Webhook is active; polling cannot run with a webhook"
                  if "webhook" in str(context.error).lower() else
                  "Another getUpdates poller is using this Telegram token; stop the other service or replica")
        logger.error("Telegram polling Conflict: %s", reason)
        return
    operation = "telegram_polling"
    if isinstance(update, Update) and update.message:
        operation = (update.message.text or "telegram_update").split(maxsplit=1)[0]
    log_failure(logger, context.error, operation=operation,
                environment=context.application.bot_data.get("environment", "unknown"))
    if isinstance(update, Update) and update.message:
        await update.message.reply_text("Không đọc được dữ liệu Binance lúc này.")


def read_help(mode, *, monitoring=False):
    lines = [
        f"📘 ATH · {mode}",
        "Chế độ chỉ đọc Binance",
        "",
        "/balance — Số dư khả dụng",
        "/positions — Vị thế đang mở",
        "/livepnl — Lãi/lỗ chưa thực hiện",
    ]
    if mode == "TESTNET · Futures Demo":
        lines.extend((
            "/get_current_price BTCUSDT — Xem giá",
        ))
    if monitoring:
        lines.extend((
            "",
            "🔎 Giám sát V0.2",
            "/status — Trạng thái và độ mới dữ liệu",
            "/sync — Đối soát ngay",
            "/adopt BTCUSDT LONG [RISK_USDT] — Tiếp quản vị thế trong ATH",
            "/release BTCUSDT LONG — Bỏ quyền tiếp quản",
            "/risk BTCUSDT LONG 20 — Ghi mức rủi ro ban đầu (USDT)",
            "/ack ALERT_ID — Xác nhận đã xem cảnh báo",
            "/intel BTCUSDT BUY — Xem nghiên cứu vị thế (nếu bật)",
        ))
    lines.extend(("", f"Monitoring: {'đã bật' if monitoring else 'chưa bật'}",
                  f"Build: {build_id()}", "/help — Mở lại hướng dẫn"))
    return "\n".join(lines)


def build_id():
    from hashlib import sha256
    from pathlib import Path
    # Source fingerprint remains usable when the platform supplies no commit SHA.
    return sha256(Path(__file__).read_bytes()).hexdigest()[:12]


async def trading_unavailable(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Lệnh chưa được gửi. Bot này đang ở chế độ chỉ đọc. "
        "Dùng bot Futures Demo Trading V0.3 để tạo bản xem trước lệnh."
    )


async def legacy_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(read_help("TESTNET · Futures Demo"))


async def monitoring_unavailable(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot này chưa bật Monitoring nên không thể tiếp quản vị thế. "
        "Đặt ATH_MONITORING=true và restart, hoặc chạy với --monitor. "
        "Không cần bật Demo Trading để dùng /adopt. "
        "Khi Monitoring đã bật: /sync rồi /adopt BTCUSDT BUY 20. "
        "20 là InitialRisk USDT, không phải số tiền mở lệnh."
    )


def resolve_environment(environment, *, portfolio_margin=False, demo_trading=False):
    """Resolve startup mode; an environment never enables execution by itself."""
    if portfolio_margin and demo_trading:
        raise ValueError("Demo trading cannot use Live Portfolio Margin")
    selected = environment or (
        "live" if portfolio_margin else "demo" if demo_trading else
        os.getenv("ATH_ENVIRONMENT", "demo")
    )
    selected = selected.strip().lower()
    if selected == "testnet":
        selected = "demo"
    if selected not in {"demo", "live"}:
        raise ValueError("ATH_ENVIRONMENT must be demo (testnet) or live")
    if (selected == "live" and demo_trading) or (selected == "demo" and portfolio_margin):
        raise ValueError("Environment conflicts with the selected execution mode")
    return selected


def telegram_token_for(environment):
    field = "TELEGRAM_DEMO_BOT_TOKEN" if environment == "demo" else "TELEGRAM_BOT_TOKEN"
    token = os.getenv(field, "").strip()
    if not token:
        raise ValueError(f"Configure {field} for the {environment} environment")
    if environment == "demo" and token == os.getenv("TELEGRAM_BOT_TOKEN", "").strip():
        raise ValueError("Demo and Live must use separate Telegram bot tokens")
    return token


def env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    if value.strip().lower() not in {"true", "false"}:
        raise ValueError(f"{name} must be true or false")
    return value.strip().lower() == "true"


def demo_state_directory(cli_path):
    if cli_path is not None:
        return cli_path
    configured = os.getenv("ATH_DEMO_STATE", "").strip()
    if configured:
        return Path(configured)
    legacy = Path(".ath-demo")
    mount = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip()
    if not mount or not Path(mount).is_absolute():
        return legacy
    if (legacy / "monitor.sqlite").exists():
        logger.warning("Using the existing .ath-demo database; set ATH_DEMO_STATE after migrating it to the volume.")
        return legacy
    return Path(mount) / "demo"


def create_read_monitor(environment, state, config_path, chat):
    from hashlib import sha256
    from ath.live.config import Config
    from ath.live.store import Store
    from ath.live.service import Monitor
    from ath.live.telegram import TelegramMonitoring
    from ath.live.watchdog import Heartbeat
    config = Config.load(config_path)
    if config.environment is not None and config.environment != environment:
        raise ValueError("Monitoring policy belongs to the other environment")
    demo = environment == "demo"
    prefix = "BINANCE_TESTNET" if demo else "BINANCE"
    key, secret = os.getenv(prefix + "_API_KEY"), os.getenv(prefix + "_API_SECRET")
    if not key or not secret:
        raise ValueError(f"Both {environment} Binance credentials are required for Monitoring")
    if demo and (config.unimmr_verified or "unimmr" in config.thresholds):
        raise ValueError("Portfolio Margin uniMMR policy cannot be used for Demo")
    store = Store(state)
    field, other = ("demo_account_binding", "account_binding") if demo else ("account_binding", "demo_account_binding")
    binding = sha256(key.encode()).hexdigest()
    with store.transaction() as db:
        if Store.read(db, other) is not None:
            raise ValueError("Monitoring state belongs to the other environment")
        if Store.read(db, field, binding) != binding:
            raise ValueError("Monitoring state belongs to a different API key")
        Store.write(db, field, binding)
    if demo:
        from ath.demo.adapter import DemoSource
        source = DemoSource(key, secret, config, None)
    else:
        from ath.live.adapters import BinanceSource
        source = BinanceSource(PortfolioMarginReader(key, secret), config)
    handler = TelegramMonitoring(Monitor(store, config), source, Heartbeat(state), chat)
    handler.environment = environment
    handler.notification_label = "🧪 DEMO\n" if demo else ""
    return handler


def main():
    global client
    parser = argparse.ArgumentParser(description="Owner-only Binance position queries")
    parser.add_argument("--environment", choices=("demo", "testnet", "live"),
                        help="Binance environment (default: ATH_ENVIRONMENT or demo)")
    parser.add_argument("--portfolio-margin", action="store_true",
                        help="Read Live USD-M positions from Binance Portfolio Margin")
    parser.add_argument("--monitor", action="store_true", help="Enable read-only Monitoring")
    parser.add_argument("--monitor-state", type=Path)
    parser.add_argument("--monitor-config", type=Path)
    parser.add_argument("--demo-trading", action="store_true", help="Enable manual Demo execution")
    parser.add_argument("--demo-config", type=Path)
    parser.add_argument("--demo-state", type=Path)
    args = parser.parse_args()
    try:
        environment = resolve_environment(args.environment,
                                          portfolio_margin=args.portfolio_margin,
                                          demo_trading=args.demo_trading)
        explicit_environment = args.environment or os.getenv("ATH_ENVIRONMENT")
        demo_read_only = environment == "demo" and env_bool("ATH_DEMO_READ_ONLY")
        if args.demo_trading and (demo_read_only or args.monitor
                                  or (os.getenv("ATH_ENVIRONMENT", "").strip().lower() == "live"
                                      and args.environment is None)):
            raise ValueError("Demo trading conflicts with the selected read-only mode")
        demo_trading = args.demo_trading or (
            environment == "demo" and bool(explicit_environment) and not demo_read_only and not args.monitor
        )
        telegram_token = telegram_token_for(environment)
        monitor_enabled = not demo_trading and (args.monitor or env_bool("ATH_MONITORING"))
        if args.monitor_config is None and os.getenv("ATH_MONITOR_CONFIG"):
            args.monitor_config = Path(os.environ["ATH_MONITOR_CONFIG"])
        args.monitor_state = args.monitor_state or Path(os.getenv("ATH_MONITOR_STATE") or
                             (".ath-demo-monitor" if environment == "demo" else ".ath-live"))
    except ValueError as exc:
        parser.error(str(exc))
    args.portfolio_margin = environment == "live"
    if environment == "live" and (not BINANCE_MAINNET_API_KEY or not BINANCE_MAINNET_API_SECRET):
        parser.error("Live requires both Live API credentials; Demo fallback is disabled")
    if demo_trading:
        if args.demo_config is None and os.getenv("ATH_DEMO_CONFIG"):
            args.demo_config = Path(os.environ["ATH_DEMO_CONFIG"])
        args.monitor_config = args.monitor_config or Path(__file__).resolve().with_name("config") / "monitor-demo-research.json"
        args.demo_state = demo_state_directory(args.demo_state)
        from ath.demo.telegram import run
        try:
            run(args.demo_config, args.monitor_config, args.demo_state)
        except (OSError, ValueError, KeyError, ArithmeticError, RuntimeError) as exc:
            parser.error(str(exc))
        return
    for field in ("TELEGRAM_OWNER_USER_ID", "TELEGRAM_OWNER_CHAT_ID"):
        value = os.getenv(field, "")
        if not value.isascii() or not value.isdecimal() or int(value) <= 0:
            raise SystemExit(f"Configure {field} before starting ATH")

    builder = Application.builder().token(telegram_token)
    monitoring = None
    if monitor_enabled:
        try:
            monitoring = create_read_monitor(environment, args.monitor_state, args.monitor_config,
                                             int(os.environ["TELEGRAM_OWNER_CHAT_ID"]))
        except (OSError, ValueError, KeyError, ArithmeticError) as exc:
            parser.error(str(exc))
        builder.post_stop(monitoring.stop).post_shutdown(monitoring.stop)
    menu_names = []

    async def on_start(app):
        logger.info("ATH startup: build=%s environment=%s monitoring=%s bot=@%s",
                    build_id(), environment, bool(monitoring), app.bot.username)
        await register_command_menu(app.bot, int(os.environ["TELEGRAM_OWNER_CHAT_ID"]), menu_names)
        if monitoring:
            await monitoring.start(app)

    builder.post_init(on_start)
    application = builder.build()
    application.bot_data["environment"] = environment
    application.add_error_handler(report_read_error)
    application.add_handler(TypeHandler(Update, require_owner), group=-1)
    if args.portfolio_margin:
        reader = PortfolioMarginReader(BINANCE_MAINNET_API_KEY, BINANCE_MAINNET_API_SECRET)

        async def portfolio_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
            await update.message.reply_text(
                read_help("LIVE · Portfolio Margin", monitoring=monitoring is not None)
            )

        async def show_portfolio(update: Update, *, pnl_only=False):
            positions = await asyncio.to_thread(reader.fetch_positions)
            label = "PnL" if pnl_only else "Vị thế đang mở"
            title = f"📊 <b>{label} · {len(positions)}</b>\n<i>LIVE · Portfolio Margin USD-M</i>"
            blocks = [
                f"{p.heading()}\n{p.pnl_line()}" if pnl_only else
                p.detail() + (monitoring.position_suffix(p.symbol, p.side, p.quantity) if monitoring else "")
                for p in positions
            ] or ["Không có vị thế mở."]
            chunk = title
            for block in blocks:
                if len(chunk) + 2 + len(block) > 3900:
                    await update.message.reply_text(chunk, parse_mode="HTML")
                    chunk = title
                chunk += "\n\n" + block
            await update.message.reply_text(chunk, parse_mode="HTML")

        async def portfolio_positions(update: Update, context: ContextTypes.DEFAULT_TYPE):
            await show_portfolio(update)

        async def portfolio_pnl(update: Update, context: ContextTypes.DEFAULT_TYPE):
            await show_portfolio(update, pnl_only=True)

        async def portfolio_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
            balance = await asyncio.to_thread(reader.fetch_balance)
            await update.message.reply_text(balance.detail(), parse_mode="HTML")

        help_handler = portfolio_help
        commands = (("balance", portfolio_balance), ("positions", portfolio_positions),
                    ("livepnl", portfolio_pnl))
    else:
        client = get_binance_client()
        async def demo_help(update, context):
            await update.message.reply_text(read_help("TESTNET · Futures Demo", monitoring=monitoring is not None))
        async def demo_positions(update, context):
            await positions(update, context, monitoring=monitoring)
        help_handler = demo_help
        commands = (
            ("balance", balance), ("positions", demo_positions), ("livepnl", live_pnl),
            ("get_current_price", get_current_price),
        )
    if monitoring:
        commands += tuple((name, monitoring.command)
                          for name in ("status", "sync", "adopt", "release", "risk", "ack"))
        commands += (("intel", monitoring.command),)
        application.add_handler(CommandHandler(("adpot", "adpto"), monitoring.command,
                                              filters=filters.UpdateType.MESSAGE))
    else:
        application.add_handler(CommandHandler(
            ("status", "sync", "adopt", "adpot", "adpto", "release", "risk", "ack", "intel"),
            monitoring_unavailable, filters=filters.UpdateType.MESSAGE,
        ))
    for command, handler in (("start", help_handler), ("help", help_handler), *commands):
        menu_names.append(command)
        application.add_handler(CommandHandler(command, handler, filters=filters.UpdateType.MESSAGE))
    application.add_handler(CommandHandler(
        ("market", "limit", "tp", "sl", "confirm", "order"),
        trading_unavailable,
        filters=filters.UpdateType.MESSAGE,
    ))
    application.add_handler(MessageHandler(filters.COMMAND & filters.UpdateType.MESSAGE, help_handler))
    if monitoring:
        from ath.storage import executor_lock
        with executor_lock("demo-trading" if environment == "demo" else "live-monitor"):
            application.run_polling(allowed_updates=["message"])
    else:
        application.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
