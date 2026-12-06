"""Compact presentation of the monitored Demo positions."""
from decimal import Decimal
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from ath.live.risk import LEVELS
from ath.live.telegram import display_number, position_summary
from ath.telegram_format import pnl_badge
from .protection import protection_lines

PAGE_SIZE = 5


def verified_total_pnl(positions, fresh):
    if not fresh or any(p["quality"] != "VALID" for p in positions):
        return None
    return sum((Decimal(p["row"]["pnl"]) for p in positions), Decimal(0))


def position_header(positions, fresh):
    icon, label = pnl_badge(verified_total_pnl(positions, fresh))
    sync = "Đã đối soát" if fresh else "Chưa đối soát · dữ liệu có thể cũ"
    return f"🧪 DEMO · Vị thế: {len(positions)} · {icon} Tổng PnL: {label} USDT\n{sync}"


def compact_position(position, orders, fresh):
    row = position["row"]
    valid = fresh and position["quality"] == "VALID"
    risk = position.get("severity", "UNKNOWN") if valid else "UNKNOWN"
    coverage = position.get("coverage", "UNKNOWN") if valid else "UNKNOWN"
    pnl_icon, pnl_value = pnl_badge(row["pnl"])
    protections = protection_lines(orders if valid else None, position["symbol"], position["side"], row["mode"])
    giveback = position.get("metrics", {}).get("giveback") if valid else None
    tail = f"Peak: {display_number(position['mfe'])} USDT"
    if giveback is not None:
        tail += f" · Giveback: {display_number(Decimal(giveback) * 100)}%"
    watched = "Đã tiếp quản" if position["adopted"] else "Đang theo dõi"
    return "\n".join((
        f"{position['symbol']} {position['side']} · Qty {row['quantity']} · {pnl_icon} PnL {pnl_value} USDT",
        f"Entry {row.get('entry') or 'N/A'} · Mark {row.get('mark') or 'N/A'}",
        " · ".join(line if len(line) <= 160 else line[:157] + "…" for line in protections),
        f"Coverage {coverage} · Risk {risk} · {watched}",
        tail,
    ))


def sorted_positions(positions):
    return sorted(positions.values(), key=lambda p: (-LEVELS.get(p.get("severity"), -1), p["symbol"], p["side"]))


def position_buttons(p, session, page):
    watch = "release" if p["adopted"] else "adopt"
    return [
        button(f"Chi tiết {p['symbol']} {p['side']}", session, "detail", page, p["id"]),
        button("Release" if p["adopted"] else "Adopt", session, watch, page, p["id"]),
        button("Edit TP/SL", session, "edit", page, p["id"]),
    ]


def button(label, session, action, page, lifecycle=None):
    data = f"demo:{session}:{action}:{page}"
    if lifecycle is not None:
        data += f":{lifecycle}"
    return InlineKeyboardButton(label, callback_data=data)


def position_page(positions, orders, fresh, session, page=0):
    pages = max(1, (len(positions) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    visible = positions[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    lines = [position_header(positions, fresh)]
    if pages > 1:
        lines.append(f"Trang {page + 1}/{pages}")
    lines.extend(compact_position(p, orders, fresh) for p in visible)
    keyboard = [position_buttons(p, session, page) for p in visible]
    navigation = []
    if page > 0:
        navigation.append(button("‹ Trước", session, "page", page - 1))
    if page + 1 < pages:
        navigation.append(button("Sau ›", session, "page", page + 1))
    if navigation:
        keyboard.append(navigation)
    keyboard.append([button(label, session, action, page) for label, action in (
        ("Market", "market"), ("Limit", "limit"), ("Refresh", "page"),
    )])
    return "\n\n".join(lines), InlineKeyboardMarkup(keyboard)


def position_detail(p, zone, fresh):
    return position_summary(p, zone, fresh=fresh)


def protection_comparison(p, orders, targets):
    lines = [f"{p['symbol']} {p['side']} · vòng đời {p['id']}"]
    entry = p["row"].get("entry")
    existing = protection_lines(orders, p["symbol"], p["side"], p["row"]["mode"])
    for label, old in zip(("TP", "SL"), existing):
        if label not in targets:
            continue
        proposed = targets[label]
        lines.append(f"{old} → {proposed:f}")
        if label == "SL" and entry is not None:
            direction = 1 if p["side"] == "LONG" else -1
            risk = max(Decimal(0), (Decimal(entry) - proposed) * Decimal(p["row"]["quantity"]) * direction)
            lines.append(f"Lỗ ước tính tại mức SL: {display_number(risk)} USDT, trước phí và trượt giá.")
    lines.append("Đối chiếu giá. Thay lệnh đang mở hoặc nhiều mức qua Binance Demo UI.")
    return "\n".join(lines)

