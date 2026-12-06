"""Alert decisions and durable delivery. All times are milliseconds."""
import hashlib
import json

from .overnight import sleep_period
from .risk import LEVELS
from .store import Store


def enqueue(db, event_id, severity, body, due):
    db.execute("INSERT OR IGNORE INTO outbox (id,severity,body,status,due) VALUES (?,?,?,?,?)",
               (event_id, severity, body, "PENDING", due))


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
            body = f"{effective} | {scope} | {kind} | {result['reason']} | {action}\n/ack {event_id}"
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
                        f"{effective} | {scope} | {kind} | {pending['reason']}\n/ack {event_id}",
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
