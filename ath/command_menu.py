"""Telegram command suggestions for the Owner's private chat."""
import logging

from telegram import BotCommand, BotCommandScopeChat
from telegram.error import TelegramError
from telegram.ext import CommandHandler, filters


DESCRIPTIONS = {
    "start": "Bắt đầu",
    "help": "Xem hướng dẫn",
    "balance": "Xem số dư khả dụng",
    "positions": "Xem vị thế đang mở",
    "livepnl": "Xem lãi lỗ chưa thực hiện",
    "get_current_price": "Xem giá theo mã cặp",
    "status": "Xem trạng thái giám sát",
    "intel": "Xem nghiên cứu vị thế theo symbol và chiều",
    "sync": "Đối soát ngay",
    "adopt": "Tiếp quản vị thế",
    "adpot": "Tiếp quản vị thế (bí danh adopt)",
    "adpto": "Tiếp quản vị thế (bí danh adopt)",
    "release": "Bỏ quyền tiếp quản vị thế",
    "risk": "Ghi mức rủi ro ban đầu",
    "ack": "Xác nhận đã xem cảnh báo",
    "market": "Tạo bản xem trước lệnh Market",
    "limit": "Tạo bản xem trước lệnh Limit",
    "tp": "Tạo bản xem trước Take Profit",
    "sl": "Tạo bản xem trước Stop Loss",
    "confirm": "Xác nhận mã lệnh đã xem trước",
    "order": "Xem và đối soát trạng thái lệnh",
    "config": "Xem và đổi giới hạn USDT mỗi lệnh Demo",
    "edit": "Xem trước TP hoặc SL cho vị thế Demo",
}


def install_menu_handlers(application, routes):
    commands = []
    for names, handler in routes:
        names = (names,) if isinstance(names, str) else names
        for name in names:
            if name not in DESCRIPTIONS:
                raise ValueError(f"Missing Telegram menu description for /{name}")
            if name in commands:
                raise ValueError(f"Duplicate Telegram command /{name}")
            application.add_handler(CommandHandler(name, handler, filters=filters.UpdateType.MESSAGE))
            commands.append(name)
    return tuple(commands)


async def register_command_menu(bot, chat_id, commands):
    menu = [BotCommand(name, DESCRIPTIONS[name]) for name in commands]
    try:
        await bot.set_my_commands(menu, scope=BotCommandScopeChat(chat_id))
    except TelegramError as exc:
        logging.getLogger(__name__).warning("Telegram command menu registration failed: %s", type(exc).__name__)
    else:
        logging.getLogger(__name__).info("Registered %d Telegram commands", len(menu))
