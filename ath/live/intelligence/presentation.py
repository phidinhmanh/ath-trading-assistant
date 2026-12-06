from decimal import Decimal
from datetime import datetime
from ..overnight import owner_timezone
from .config import INTERVALS


def numeric(value):
    if value is None:
        return "N/A"
    return format(Decimal(str(value)), ".4f")


def formatted_time(value, zone="Asia/Bangkok"):
    if value is None:
        return "N/A"
    try:
        return datetime.fromtimestamp(value / 1000, owner_timezone(zone)).isoformat(timespec="seconds")
    except (ValueError, TypeError, OverflowError, OSError):
        return "N/A"


def health_line(health, now, stale_ms):
    if not health:
        return "INTEL: RESEARCH — WARMING_UP (chưa có vòng xử lý)"
    state = health["state"]
    if state == "BUDGET_BLOCKED":
        state += " (nến bổ sung)"
    if now - health["at"] > stale_ms:
        state = "STALE (lần cuối: " + state + ")"
    line = (f"INTEL: RESEARCH — {state} | vị thế: {health['position_count']} | "
            f"1m hợp lệ: {health['valid_1m']} | budget bị chặn liên tiếp: {health['budget_blocked_consecutive']}")
    if health.get("reserve") is not None and health.get("cycle_budget") is not None:
        line += f" | reserve/budget: {health['reserve']}/{health['cycle_budget']}"
    if health.get("errors"):
        line += " | lỗi: " + ", ".join(sorted(set(health["errors"].values())))
    return line


def render(position, summary, now, stale_ms, *, zone="Asia/Bangkok", health=None):
    side = "BUY" if position["side"] == "LONG" else "SELL"
    if not summary:
        return f"INTEL: RESEARCH | {position['symbol']} {side}\nChưa có kết quả; chạy /sync để warm-up."
    quality = summary.get("quality", "UNKNOWN")
    if now - summary["at"] > stale_ms:
        quality = "STALE"
    lines = [f"🔬 INTEL: RESEARCH | {position['symbol']} {side} | vòng đời {position['id']}",
             f"Quality: {quality} | Bắt đầu quan sát: {formatted_time(summary.get('observed_from'), zone)}",
             f"Snapshot: {formatted_time(summary['at'], zone)}",
             "Nghiên cứu, không thay Risk/Alert và không gửi lệnh."]
    if health is not None:
        lines.append(health_line(health, now, stale_ms))
    for timeframe in INTERVALS:
        item = summary.get("atr", {}).get(timeframe, {})
        lines.append(f"ATR{summary.get('atr_period', 14)} {timeframe} · Mark: {numeric(item.get('value'))} USDT | SL/ATR: {numeric(item.get('distance'))} | "
                     f"{item.get('quality', 'UNKNOWN')} · {item.get('reason', 'ATR_WARMUP')}")
    cusum, dc, er = (summary.get(name, {}) for name in ("cusum", "dc", "er"))
    lines += [f"CUSUM: {numeric(cusum.get('value'))} | {cusum.get('reason', summary.get('reason', 'CUSUM_WARMUP'))}",
              f"DC: {dc.get('phase', 'UNKNOWN')} | {dc.get('reason', summary.get('reason', 'DC_WARMUP'))}",
              f"DC gần nhất: {dc.get('last_event', 'N/A')} | Nến đóng: {formatted_time(dc.get('last_event_at'), zone)}",
              f"ER{summary.get('er_period', 20)}: {numeric(er.get('value'))} | {er.get('regime', 'UNKNOWN')} | {er.get('reason', 'ER_WARMUP')}",
              f"EWMA xác nhận biến động: {er.get('volatility', 'UNKNOWN')}",
              "DC dùng giá đóng 1m; delta cố định chưa chuẩn hóa theo symbol."]
    if summary.get("errors"):
        lines.append("Research errors: " + ", ".join(f"{key}={value}" for key, value in summary["errors"].items()))
    return "\n".join(lines)
