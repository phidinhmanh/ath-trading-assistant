"""Owner-only Live Monitoring handlers. Authorization stays at bot ingress."""
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
import sqlite3
import time

from ath.telegram_format import pnl_badge, reply_mono
from .alerts import claim, recover_delivery, settle
from .watchdog import send
from .overnight import owner_timezone


def now_ms():
    return time.time_ns() // 1_000_000


def display_number(value, digits=2):
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            return "N/A"
        return format(number, f".{digits}f")
    except (ValueError, ArithmeticError):
        return "N/A"


def position_summary(position, zone="Asia/Bangkok", *, fresh=True):
    p, values = position, position.get("metrics", {})
    side = "BUY" if p["side"] == "LONG" else "SELL"
    risk = Decimal(p["risk"]) if p.get("risk") else None
    pnl = Decimal(p["row"]["pnl"])
    pnl_icon, pnl_value = pnl_badge(pnl)
    r = pnl / risk if risk and risk > 0 else None
    valid = fresh and p["quality"] == "VALID"
    quality = p["quality"] if fresh or p["quality"] != "VALID" else "STALE"
    timezone = owner_timezone(zone)
    def timestamp(value):
        return datetime.fromtimestamp(value / 1000, timezone).isoformat(sep=" ", timespec="seconds") if value is not None else "N/A"

    segment_start = p.get("segment_started_at", p["observed"] if p["segment"] == 1 else None)
    last_observation = p.get("last_observation_at", p["row"].get("anchor"))
    duration = (str(timedelta(seconds=max(0, last_observation - segment_start) // 1000))
                if segment_start is not None and last_observation is not None else "N/A")
    reasons = [f["reason"] for f in p.get("findings", {}).values()
               if f.get("severity") in {"WATCH", "WARNING", "CRITICAL"}]
    lines = [f"{'🟢' if p['side'] == 'LONG' else '🔴'} {p['symbol']} {side} · vòng đời {p['id']}",
             f"{'Đã tiếp quản' if p['adopted'] else 'Đang theo dõi'} | {quality} | Risk: {p.get('severity', 'UNKNOWN') if valid else 'UNKNOWN'}",
             f"🛡️ Coverage: {p.get('coverage', 'UNKNOWN') if valid else 'UNKNOWN'}",
             f"{pnl_icon} PnL: {pnl_value} USDT | InitialRisk: {display_number(risk)} USDT | R: {display_number(r) if valid else 'N/A'}",
             f"📈 MAE/MFE quan sát (đoạn hiện tại): {display_number(p['mae'])}/{display_number(p['mfe'])} USDT",
             f"Observation Started At: {timestamp(segment_start)} | Segment ID: {p['id']}.{p['segment']}",
             f"MAE At: {timestamp(p.get('mae_at'))}\nMFE At: {timestamp(p.get('mfe_at'))}",
             f"Last Reset At: {timestamp(p.get('last_reset_at'))} | Reset Reason: {p.get('reset_reason', 'N/A')}",
             f"Observation Duration: {duration}",
             f"↩️ Giveback: {display_number(Decimal(values['giveback']) * 100) + '%' if valid and values.get('giveback') is not None else 'N/A'} ({values.get('giveback_state', 'UNKNOWN') if valid else 'UNKNOWN'})",
             f"📏 SL/ATR: {display_number(values.get('atr_distance'))} | ATR14 (1m · Mark): {display_number(values.get('atr'))} USDT",
             f"🌊 EWMA nhanh/chậm: {display_number(values.get('ewma'))}"]
    if reasons:
        lines.append("⚠️ " + ", ".join(reasons))
    return "\n".join(lines)


async def deliver_once(app, store, config, chat, label=""):
    rows = await asyncio.to_thread(claim, store, config, now_ms())
    if not rows:
        return
    result = await asyncio.to_thread(send, app.bot.token, chat, label + "\n\n".join(row["body"] for row in rows))
    await asyncio.to_thread(settle, store, rows, now_ms(), **result)


class TelegramMonitoring:
    def __init__(self, monitor, source, heartbeat, chat):
        self.monitor = monitor
        self.source = source
        self.heartbeat = heartbeat
        self.chat = chat
        self.tasks = []
        self.notification_label = ""
        self.delivery_failed = False
        self.sync_lock = asyncio.Lock()

    async def sync(self):
        async with self.sync_lock:
            return await asyncio.to_thread(self.monitor.sync, self.source)

    async def start(self, app):
        config, store = self.monitor.config, self.monitor.store
        await asyncio.to_thread(recover_delivery, store, now_ms(), False)
        self.tasks = [
            asyncio.create_task(self.poll()),
            asyncio.create_task(self.beat()),
        ]
        if config.notify:
            self.tasks.append(asyncio.create_task(self.delivery(app)))

    async def stop(self, app):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def poll(self):
        while True:
            try:
                await self.sync()
            except (OSError, ValueError, ArithmeticError, RuntimeError, sqlite3.Error):
                self.monitor.ready = False
            await asyncio.sleep(self.monitor.config.poll)

    async def beat(self):
        while True:
            await asyncio.to_thread(self.heartbeat.write, self.monitor.ready)
            await asyncio.sleep(self.monitor.config.poll)

    async def delivery(self, app):
        while True:
            try:
                if self.delivery_failed:
                    await asyncio.to_thread(recover_delivery, self.monitor.store, now_ms(), False)
                await deliver_once(app, self.monitor.store, self.monitor.config, self.chat, self.notification_label)
                self.delivery_failed = False
            except (OSError, ValueError, KeyError, RuntimeError, sqlite3.Error):
                self.delivery_failed = True
            await asyncio.sleep(2)

    async def command(self, update, context):
        message = update.message
        command = message.text.split()[0].split("@")[0].lower()
        if command in {"/adpot", "/adpto"}:
            command = "/adopt"
        args = context.args
        try:
            if command == "/sync" and not args:
                records = await self.sync()
                critical = sum(r["severity"] == "CRITICAL" for r in records)
                status, positions = self.monitor.read_status()
                result = f"Critical: {critical}\n{self.status(status, positions)}"
            elif command == "/status" and not args:
                result = self.status(*self.monitor.read_status())
            elif command == "/intel":
                result = self.intel(args)
            elif command == "/ack" and len(args) == 1:
                result = self.monitor.ack(args[0], update.effective_user.id, now_ms())
            elif ((command == "/adopt" and len(args) in (2, 3))
                  or (command == "/release" and len(args) == 2)
                  or (command == "/risk" and len(args) == 3)):
                symbol, side = (token.upper() for token in args[:2])
                side = {"BUY": "LONG", "SELL": "SHORT"}.get(side, side)
                if side not in {"LONG", "SHORT"}:
                    raise ValueError("Side phải là BUY hoặc SELL (cũng nhận LONG/SHORT)")
                position = self.monitor.mutate_position(
                    command[1:], symbol, side, update.effective_user.id, now_ms(),
                    args[2] if len(args) == 3 else None,
                )
                display_side = "BUY" if side == "LONG" else "SELL"
                result = (f"{symbol} {display_side} | vòng đời {position['id']} | "
                          f"{'Đã tiếp quản' if position['adopted'] else 'Đang theo dõi'} | "
                          f"InitialRisk: {display_number(position['risk'])} USDT\n"
                          f"Alert: {'đã bật theo policy' if self.monitor.config.notify else 'SHADOW — chỉ ghi nhận, chưa gửi Telegram'}\n"
                          "Dùng /status để xem kết quả giám sát.")
            else:
                result = ("SIDE = BUY hoặc SELL. Dùng /status, /sync, /intel SYMBOL [SIDE], /adopt SYMBOL SIDE [RISK_USDT], "
                          "/release SYMBOL SIDE, /risk SYMBOL SIDE RISK_USDT, /ack ALERT_ID")
        except (ValueError, ArithmeticError) as exc:
            result = str(exc) or "Tham số không hợp lệ"
        for start in range(0, max(len(result), 1), 3900):
            await reply_mono(message, result[start:start + 3900])

    def intel(self, args):
        from .intelligence.engine import read_summary, read_health
        from .intelligence.presentation import render
        config = self.monitor.config.intelligence
        if not config.enabled:
            return "INTEL: OFF — chưa bật nghiên cứu trong policy Monitoring."
        if len(args) not in (1, 2):
            return "Dùng /intel SYMBOL [BUY|SELL]; cũng nhận LONG/SHORT."
        symbol = args[0].upper()
        side = {"BUY": "LONG", "SELL": "SHORT"}.get(args[1].upper(), args[1].upper()) if len(args) == 2 else None
        if side is not None and side not in {"LONG", "SHORT"}:
            return "Side phải là BUY/SELL hoặc LONG/SHORT."
        _, positions = self.monitor.read_status()
        matches = [p for p in positions.values() if p["symbol"] == symbol and (side is None or p["side"] == side)]
        if not matches:
            return "Không có vị thế phù hợp; /intel cần vòng đời vị thế đang mở."
        if len(matches) != 1:
            return "Có nhiều side; dùng /intel SYMBOL BUY hoặc /intel SYMBOL SELL."
        try:
            summary = read_summary(self.monitor.store, matches[0], config)
            health = read_health(self.monitor.store, config)
        except sqlite3.Error:
            return "INTEL: RESEARCH — không đọc được dữ liệu nghiên cứu; baseline vẫn chạy riêng."
        return render(matches[0], summary, now_ms(), self.monitor.config.stale * 1000,
                      zone=self.monitor.config.zone, health=health)

    def status(self, snapshot, positions):
        cm = snapshot.get("cm")
        cm_label = "Chưa xác minh" if cm is None else "Có vị thế ngoài phạm vi giám sát" if cm else "Không có vị thế"
        age = now_ms() - snapshot.get("at", 0)
        state = "Đã đối soát" if self.monitor.ready and age <= self.monitor.config.stale * 1000 else "Chưa đối soát"
        errors = ", ".join(snapshot.get("errors", {})) or "không"
        if self.delivery_failed:
            errors += " | gửi cảnh báo đang suy giảm"
        last = snapshot.get("last_success")
        from datetime import datetime
        time_label = (datetime.fromtimestamp(last / 1000, owner_timezone(self.monitor.config.zone)).isoformat(timespec="seconds")
                      if last is not None else "N/A")
        with self.monitor.store.transaction() as db:
            account = self.monitor.store.read(db, "account_snapshot", {})
        data = account.get("data", {})
        ratio = data.get("uniMMR")
        quality = "cũ" if now_ms() - account.get("at", 0) > self.monitor.config.stale * 1000 or "account" in snapshot.get("errors", {}) else "mới"
        health = (f"Portfolio Margin: {data.get('accountStatus', 'UNKNOWN')} | "
                  f"uniMMR {'ratio' if self.monitor.config.unimmr_verified else 'raw'}: "
                  f"{ratio if ratio is not None else 'N/A'} ({quality})")
        if getattr(self, "environment", "live") == "demo":
            health = "🧪 Futures Demo: uniMMR/Portfolio Margin không áp dụng."
        alert = "🔔 Alert: đã bật theo policy" if self.monitor.config.notify else "🔕 Alert: SHADOW — chỉ ghi nhận, chưa gửi Telegram"
        intel = "INTEL: OFF"
        if self.monitor.config.intelligence.enabled:
            from .intelligence.engine import read_health
            from .intelligence.presentation import health_line
            try:
                intel = health_line(read_health(self.monitor.store, self.monitor.config.intelligence),
                                    now_ms(), self.monitor.config.stale * 1000)
            except sqlite3.Error:
                intel = "INTEL: RESEARCH — DEGRADED | không đọc được trạng thái nghiên cứu"
        if self.monitor.intelligence_error:
            intel += " | ERROR: " + self.monitor.intelligence_error
        blocks = [position_summary(p, self.monitor.config.zone, fresh=state == "Đã đối soát")
                  for p in list(positions.values())[:5]]
        if len(positions) > 5:
            blocks.append(f"Còn {len(positions) - 5} vị thế; xem /positions.")
        return (f"{state} | UM: {len(positions)} | COIN-M: {cm_label}\n"
                f"Lần đọc vị thế hợp lệ: {time_label} | Nguồn lỗi: {errors}\n{health}\n{alert}\n{intel}\n"
                "N/A: thiếu dữ liệu hoặc tham số; không đồng nghĩa an toàn.\n\n" + "\n\n".join(blocks))

    def position_suffix(self, symbol, side, quantity):
        status, positions = self.monitor.read_status()
        p = positions.get(f"{symbol}:{side}")
        if (not self.monitor.ready or not p or p["quality"] != "VALID"
                or now_ms() - status.get("at", 0) > self.monitor.config.stale * 1000
                or quantity != Decimal(p["row"]["quantity"])):
            return "\n🕓 Chưa đối soát trạng thái giám sát"
        return "\n🔎 " + position_summary(p, self.monitor.config.zone)
