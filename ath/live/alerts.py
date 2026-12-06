"""Alert decisions and durable delivery. All times are milliseconds."""
import hashlib
import json

from .metrics import optional
from .overnight import sleep_period
from .risk import LEVELS
from .store import Store


def enqueue(db, event_id, severity, body, due):
    db.execute("INSERT OR IGNORE INTO outbox (id,severity,body,status,due) VALUES (?,?,?,?,?)",
               (event_id, severity, body, "PENDING", due))


NOTICE_LEVELS = {
    "CRITICAL": "🔴 Cần kiểm tra ngay",
    "WARNING": "🟠 Cảnh báo",
    "WATCH": "🔵 Theo dõi",
}


def alert_target(scope):
    if scope == "ACCOUNT":
        return "Tài khoản"
    parts = scope.split(":")
    return " ".join(parts[:2]) if len(parts) == 3 else scope


def alert_body(level, scope, kind, reason, action, event_id, values):
    target = alert_target(scope)
    title = NOTICE_LEVELS.get(level, "🔵 Thông báo")
    titles = {
        "PROTECTION_NONE": "Chưa có Stop Loss bảo vệ vị thế này. Xem /positions để kiểm tra lệnh bảo vệ.",
        "PROTECTION_PARTIAL": "Stop Loss chỉ bảo vệ một phần vị thế. Xem /positions để kiểm tra lượng còn thiếu.",
        "PROTECTION_FULL": "Đã xác minh Stop Loss bảo vệ toàn bộ vị thế.",
        "PROFIT_THRESHOLD": "Lợi nhuận chưa thực hiện đã giảm từ đỉnh quan sát. Đây là cảnh báo Giveback.",
        "LOSS_THRESHOLD": "Lỗ đang ở mức cảnh báo theo InitialRisk. Xem /positions.",
        "STOP_THRESHOLD": "Giá đang ở gần mức kích hoạt Stop Loss. Xem /positions.",
        "SL_DATA_UNKNOWN": "Chưa kiểm tra được Stop Loss. Xem /status hoặc Binance.",
        "ADVERSE_MOVE_FAST": "Giá đang đi nhanh theo hướng bất lợi. Xem /positions.",
        "ADVERSE_MOVE_CONFIRMED": "Đã xác nhận giá biến động bất lợi. Xem /positions.",
        "BINANCE_IP_BANNED": "Binance đang chặn yêu cầu. Kiểm tra /status.",
        "MONITORING_SOURCE_DEGRADED": "Dữ liệu giám sát đang suy giảm. Xem /status.",
        "MONITORING_SOURCES_OK": "ATH đã đọc được dữ liệu giám sát trở lại.",
        "POSITION_DATA_STALE": "Dữ liệu vị thế đã cũ. Xem /status hoặc kiểm tra trực tiếp trên Binance.",
        "POSITION_DATA_ERROR": "ATH chưa đọc được dữ liệu của vị thế này. Kiểm tra trên Binance.",
        "POSITION_DATA_UNRESOLVED": "ATH chưa xác minh được vị thế sau lần đồng bộ. Xem /status.",
        "POSITION_DATA_VALID": "ATH đã xác minh lại được dữ liệu của vị thế.",
        "CM_NOT_MONITORED": "Tài khoản có vị thế COIN-M ngoài phạm vi ATH theo dõi. Kiểm tra trực tiếp trên Binance.",
        "CM_FLAT": "Không còn thấy vị thế COIN-M ngoài phạm vi theo dõi.",
        "ACCOUNT_STATUS": "Mức rủi ro tài khoản đã thay đổi. Xem /status và kiểm tra tài khoản trên Binance.",
    }
    fallback = {
        "Protection": "Trạng thái bảo vệ vị thế đã thay đổi. Xem /positions.",
        "Monitoring": "Dữ liệu giám sát đã thay đổi. Xem /status.",
        "Market": "Tình trạng biến động giá đã thay đổi. Xem /positions.",
    }
    note = titles.get(reason, fallback.get(kind, "ATH phát hiện thay đổi. Xem /status để kiểm tra."))
    if action == "RECOVERY":
        title = "🟢 Đã phục hồi"
        recovered = {
            "PROFIT_THRESHOLD": "Giveback đã về dưới mức cảnh báo.",
            "PROFIT_GIVEBACK_NOT_ARMED": "Điều kiện kích hoạt cảnh báo Giveback đã hết.",
            "LOSS_THRESHOLD": "Lỗ đã giảm dưới mức cảnh báo.",
            "STOP_THRESHOLD": "Giá đã ra khỏi vùng cảnh báo gần Stop Loss.",
            "MARKET_NORMAL": "Biến động bất lợi đã giảm dưới mức cảnh báo.",
            "ACCOUNT_STATUS": "Tài khoản đã ra khỏi mức cảnh báo theo chính sách giám sát.",
        }
        note = recovered.get(reason, titles.get(reason, "Điều kiện cảnh báo trước đó đã hết. Xem /status."))
    elif reason == "PROFIT_THRESHOLD":
        ratio = optional(values.get("value"))
        if ratio is not None:
            note = f"Lợi nhuận chưa thực hiện đã giảm {ratio:.1%} từ đỉnh quan sát. Xem /positions."
    elif reason == "PROTECTION_PARTIAL":
        ratio = optional(values.get("ratio"))
        if ratio is not None:
            note = f"Stop Loss hiện bảo vệ {ratio:.1%} khối lượng vị thế. Xem /positions để kiểm tra phần còn thiếu."
    followup = " · Nhắc lại" if action == "REPEAT" else ""
    ack = f"\nĐã xem: /ack {event_id}" if action != "RECOVERY" else ""
    return f"{title} · {target}{followup}\n{note}{ack}"


def decide(db, scope, kind, result, now, config):
    name = f"alert:{scope}:{kind}"
    previous = Store.read(db, name, {})
    old = previous.get("severity", "NORMAL")
    level = result["severity"]
    if level is None:
        action = "UNKNOWN"
    elif level != old:
        action = "RECOVERY" if level == "NORMAL" else "CHANGE"
    elif (level != "NORMAL" and (level == "CRITICAL" or not previous.get("acked"))
          and now - previous.get("last", now) >= config.repeat.get(level, 300) * 1000):
        action = "REPEAT"
    else:
        action = "UNCHANGED"
    event_id = previous.get("id")
    if action in {"CHANGE", "RECOVERY"}:
        sequence = previous.get("sequence", 0) + 1
        event_id = hashlib.sha256(f"{scope}|{kind}|{sequence}".encode()).hexdigest()[:20]
        old_id = previous.get("id")
        if old_id:
            db.execute("UPDATE outbox SET status='SUPERSEDED' WHERE (id=? OR id LIKE ?) AND status='PENDING' AND attempts=0",
                       (old_id, old_id + ":%"))
        previous.update(id=event_id, severity=level, acked=False, sequence=sequence)
    effective = "WATCH" if action == "RECOVERY" else level
    record = dict(result, scope=scope, kind=kind, at=now, action=action, id=event_id,
                  delivery_severity=effective,
                  config=config.version, path="FAST" if level == "CRITICAL" else "NORMAL")
    if action in {"CHANGE", "RECOVERY", "REPEAT"} and effective in LEVELS:
        sleeping = sleep_period(now, config)[0] == "sleep"
        cooldown = config.cooldown.get(effective, 0) * 1000
        if not config.notify:
            record["delivery"] = "SHADOW"
            previous["last"] = now
        elif effective != "CRITICAL" and sleeping:
            record["delivery"] = "SLEEP_DEFERRED"
            previous["deferred"] = dict(record)
        elif (effective != "CRITICAL" and action != "RECOVERY"
              and now - previous.get("last", -cooldown) < cooldown):
            record["delivery"] = "COOLDOWN"
            previous["deferred"] = dict(record)
        else:
            queue_id = f"{event_id}:{action}:{now}" if action == "REPEAT" else event_id
            body = alert_body(effective, scope, kind, result["reason"], action, event_id, result["values"])
            due = now if effective == "CRITICAL" else now + config.group_seconds * 1000
            enqueue(db, queue_id, effective, body, due)
            previous.update(last=now, deferred=None)
            record.update(delivery="QUEUED", queue_id=queue_id)
    elif (action == "UNCHANGED" and previous.get("deferred") and config.notify
          and sleep_period(now, config)[0] != "sleep"):
        pending = previous["deferred"]
        pending_level = pending["severity"]
        effective = old if pending_level == "NORMAL" else pending_level
        if now - previous.get("last", 0) >= config.cooldown.get(effective, 0) * 1000:
            if level != "NORMAL" and not previous.get("acked"):
                enqueue(db, event_id, effective,
                        alert_body(effective, scope, kind, pending["reason"], "CHANGE", event_id, pending.get("values", {})),
                        now + config.group_seconds * 1000)
                record.update(delivery="QUEUED", queue_id=event_id)
                previous["last"] = now
            previous["deferred"] = None
    if previous:
        if result["reason"] != previous.get("reason"):
            previous["reason"] = result["reason"]
        Store.write(db, name, previous)
    Store.decision(db, now, record)
    return record


def acknowledge(db, alert_id, owner, now):
    for row in db.execute("SELECT name, body FROM state WHERE name LIKE 'alert:%'"):
        state = json.loads(row["body"])
        if state.get("id") != alert_id:
            continue
        if state["severity"] == "NORMAL":
            return "CLOSED"
        if not state.get("acked"):
            state.update(acked=True, acked_by=owner, acked_at=now)
            Store.write(db, row["name"], state)
            Store.decision(db, now, dict(action="ACK", id=alert_id, owner=owner))
        return "ACKNOWLEDGED"
    for row in db.execute("SELECT body FROM decisions ORDER BY id DESC"):
        record = json.loads(row["body"])
        if record.get("id") == alert_id and "scope" in record:
            current = Store.read(db, f"alert:{record['scope']}:{record['kind']}", {})
            return "SUPERSEDED: " + current.get("id", "N/A")
    return "UNKNOWN_ID"


def recover_delivery(store, now, prefix):
    with store.transaction() as db:
        db.execute("""UPDATE outbox SET status='UNKNOWN', due=?, error='RESTART_IN_FLIGHT'
                      WHERE status='SENDING' AND substr(id,1,9) {op} 'watchdog:'""".format(
                          op="=" if prefix else "!="
                      ), (now,))


def claim(store, config, now, *, watchdog=False):
    op = "=" if watchdog else "!="
    with store.transaction() as db:
        if Store.read(db, "telegram_retry_at", 0) > now:
            return []
        rows = db.execute(f"""SELECT * FROM outbox WHERE status IN ('PENDING','UNKNOWN') AND due<=?
            AND substr(id,1,9) {op} 'watchdog:'
            ORDER BY CASE severity WHEN 'CRITICAL' THEN 0 WHEN 'WARNING' THEN 1 ELSE 2 END, due,id""",
                          (now,)).fetchall()
        selected, size = [], 0
        sleeping = sleep_period(now, config)[0] == "sleep"
        for row in rows:
            if sleeping and row["severity"] != "CRITICAL":
                continue
            if row["attempts"] >= config.attempts.get(row["severity"], 1):
                # Preserve UNKNOWN after exhausting attempts: delivery was never confirmed.
                db.execute("UPDATE outbox SET status=? WHERE id=?",
                           ("UNCONFIRMED" if row["status"] == "UNKNOWN" else "FAILED", row["id"]))
                continue
            if selected and (row["severity"] == "CRITICAL" or selected[0]["severity"] == "CRITICAL"):
                break
            if selected and size + len(row["body"]) + 2 > 3800:
                break
            selected.append(dict(row))
            size += len(row["body"]) + 2
            db.execute("UPDATE outbox SET status='SENDING', attempts=attempts+1 WHERE id=?", (row["id"],))
        return selected


def settle(store, rows, now, *, receipt=None, code=None, retry_after=None):
    with store.transaction() as db:
        if code == 429:
            due = now + max(1, retry_after or 60) * 1000
            Store.write(db, "telegram_retry_at", max(due, Store.read(db, "telegram_retry_at", 0)))
        for row in rows:
            _settle_row(db, row, now, receipt, code, retry_after)


def _settle_row(db, row, now, receipt, code, retry_after):
    tries = row["attempts"] + 1
    if receipt is not None:
        status, delay = "SENT", 0
    elif code in (400, 401, 403):
        status, delay = "FAILED", 0
    elif code == 429:
        status, delay = "PENDING", max(1, retry_after or 60)
    elif code is None:
        status, delay = "UNKNOWN", min(300, 15 * 2 ** min(tries, 5))
    else:
        status, delay = "PENDING", min(300, 5 * 2 ** min(tries, 6))
    db.execute("UPDATE outbox SET status=?, due=?, receipt=?, error=? WHERE id=?",
                   (status, now + delay * 1000, str(receipt) if receipt else None,
                    str(code or "DELIVERY_UNKNOWN") if not receipt else None, row["id"]))
