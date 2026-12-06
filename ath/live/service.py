"""Serialize monitoring updates independently of Telegram and replay."""
import json
import threading
import logging

from .alerts import acknowledge, decide, enqueue
from .metrics import number, evaluate, giveback_metrics
from .overnight import sleep_period
from .positions import key, reconcile, start_segment
from .risk import LEVELS, account_findings, finding, position_findings
from .store import Store


class Monitor:
    def __init__(self, store, config):
        self.store = store
        self.config = config
        self.lock = threading.Lock()
        self.ready = False
        self.intelligence_error = None
        self.intelligence_health_state = None

    def sync(self, source):
        with self.lock:
            with self.store.transaction() as db:
                previous = Store.read(db, "positions", {})
            anchors = {}
            for position in previous.values():
                symbol = position["symbol"]
                at = position["row"].get("anchor", position["observed"])
                anchors[symbol] = min(anchors.get(symbol, at), at)
            snapshot = source.collect(anchors)
            return self._apply(snapshot)

    def apply(self, snapshot):
        with self.lock:
            return self._apply(snapshot)

    def _apply(self, snapshot):
        records = self._baseline_apply(snapshot)
        if self.config.intelligence.enabled and self.config.environment == "demo":
            from .intelligence.engine import process
            try:
                with self.store.transaction() as db:
                    current_at = self.store.read(db, "sync", {}).get("at")
                if current_at == snapshot["at"]:
                    health = process(self.store, snapshot, self.config.intelligence)
                    if health["state"] != self.intelligence_health_state:
                        logging.getLogger(__name__).info("Intelligence health: %s | positions=%s | valid_1m=%s | budget_blocks=%s",
                            health["state"], health["position_count"], health["valid_1m"], health["budget_blocked_consecutive"])
                        self.intelligence_health_state = health["state"]
                self.intelligence_error = None
            except Exception as exc:
                # Research is an optional fault boundary, including programming errors.
                # Never let it invalidate an already committed baseline observation.
                self.intelligence_error = type(exc).__name__
                logging.getLogger(__name__).error("Intelligence research failed after baseline commit: %s", type(exc).__name__)
        return records

    def _baseline_apply(self, snapshot):
        now = snapshot["at"]
        config = self.config
        with self.store.transaction() as db:
            previous = Store.read(db, "positions", {})
            last = Store.read(db, "sync", {})
            if now <= last.get("at", -1):
                return []
            if snapshot["positions"] is not None:
                snapshot = dict(snapshot, positions={
                    k: dict(v, anchor=now) for k, v in snapshot["positions"].items()
                })
                # Multi-leg history may have started earlier than a given leg's anchor.
                snapshot["fills"] = dict(snapshot.get("fills", {}))
            current, archived, seq = reconcile(previous, snapshot, Store.read(db, "sequence", 0))
            for symbol, fills in snapshot.get("fills", {}).items():
                if not fills:
                    continue
                for trade in fills:
                    if "id" in trade:
                        db.execute("INSERT OR IGNORE INTO fills VALUES (?,?,?)",
                                   (symbol, str(trade["id"]), json.dumps(trade, sort_keys=True)))
            for closed in archived:
                Store.write(db, f"archive:{closed['id']}", closed)
                prefix = f"alert:{closed['symbol']}:{closed['side']}:{closed['id']}:"
                for record in db.execute("SELECT name,body FROM state WHERE substr(name,1,?)=?",
                                         (len(prefix), prefix)).fetchall():
                    alert = json.loads(record["body"])
                    db.execute("UPDATE outbox SET status='SUPERSEDED' WHERE (id=? OR id LIKE ?) AND status='PENDING' AND attempts=0",
                               (alert["id"], alert["id"] + ":%"))
                    alert.update(severity="NORMAL", deferred=None)
                    Store.write(db, record["name"], alert)
            records = []
            for ident, position in current.items():
                scope = f"{ident}:{position['id']}"
                prior = {kind: Store.read(db, f"alert:{scope}:{kind}", {}).get("severity")
                         for kind in ("Loss", "Stop", "Profit", "Market")}
                results = position_findings(position, snapshot, config, prior)
                position["metrics"] = ({name: str(value) if hasattr(value, "is_finite") else value
                                        for name, value in evaluate(position, snapshot, config).items()}
                                       if position["quality"] == "VALID" else {})
                position["findings"] = results
                position["coverage"] = results.get("Protection", {}).get("reason", "PROTECTION_UNKNOWN").removeprefix("PROTECTION_")
                severity = [item["severity"] for item in results.values() if item["severity"]]
                position["severity"] = max(severity, key=LEVELS.get) if severity else "UNKNOWN"
                position["assessment"] = ("PARTIAL" if position["quality"] != "VALID"
                    or any(item["severity"] is None for item in results.values()) else "COMPLETE")
                if position["severity"] == "NORMAL" and position["assessment"] == "PARTIAL":
                    position["severity"] = "UNKNOWN"
                records.extend(decide(db, scope, name, result, now, config)
                               for name, result in results.items())
            errors = snapshot.get("errors", {})
            if snapshot["positions"] is None or errors:
                reason = ("BINANCE_IP_BANNED" if "BINANCE_IP_BANNED" in errors.values()
                          else "MONITORING_SOURCE_DEGRADED")
                monitor = finding("CRITICAL" if reason == "BINANCE_IP_BANNED" else "WARNING",
                                  reason, errors=errors)
            else:
                monitor = finding("NORMAL", "MONITORING_SOURCES_OK")
            account = account_findings(snapshot, config)
            account["Monitoring"] = monitor
            cm = snapshot.get("cm")
            account["COIN-M"] = finding(None if cm is None else "WATCH" if cm else "NORMAL",
                                        "CM_UNKNOWN" if cm is None else "CM_NOT_MONITORED" if cm else "CM_FLAT")
            records.extend(decide(db, "ACCOUNT", name, result, now, config)
                           for name, result in account.items())
            if isinstance(snapshot.get("account"), dict):
                Store.write(db, "account_snapshot", {"at": now, "data": snapshot["account"]})
            status = dict(at=now, last_success=now if snapshot["positions"] is not None
                          and snapshot.get("positions_complete", True) and not snapshot.get("bad_positions")
                          else last.get("last_success"), errors=errors, cm=cm,
                          source_ok=snapshot["positions"] is not None)
            Store.write(db, "sync", status)
            Store.write(db, "positions", current)
            Store.write(db, "sequence", seq)
            self._overnight(db, now, current, records, status)
            self.ready = status["source_ok"]
            return records

    def _overnight(self, db, now, positions, records, status):
        period, day = sleep_period(now, self.config)
        if period is None:
            return
        state = Store.read(db, "sleep", {})
        if period == "pre" and state.get("pre") != day:
            state["pre"] = day
            needs_review = len(positions) - sum(r["kind"] == "Protection" and r["reason"] == "PROTECTION_FULL"
                                                for r in records)
            body = (f"🌙 Kiểm tra trước giờ ngủ · {len(positions)} vị thế USD-M\n"
                    f"{needs_review} vị thế thiếu SL đầy đủ hoặc chưa xác minh được bảo vệ.\n"
                    + ("Dữ liệu giám sát đang có lỗi. Xem /status.\n" if status["errors"] else "")
                    + "Xem /positions để kiểm tra từng vị thế.")
            if self.config.notify:
                enqueue(db, "pre:" + day, "WATCH", body[:3700], now)
        elif period == "sleep":
            if state.get("night") != day:
                state.update(night=day, changes=0, deferred=0, degraded=0, entries=[], begun=now)
            state["changes"] += sum(r["action"] in {"CHANGE", "RECOVERY"} for r in records)
            state["deferred"] += sum(r.get("delivery") == "SLEEP_DEFERRED" for r in records)
            state["degraded"] += bool(status["errors"])
            for record in records:
                if record["action"] in {"CHANGE", "RECOVERY"}:
                    summary = f"{record['scope']} {record['kind']} {record['action']}"
                    state["entries"] = (state.get("entries", []) + [summary])[-10:]
        elif state.get("night") and state.get("morning") != state["night"]:
            state["morning"] = state["night"]
            body = (f"☀️ Tóm tắt buổi sáng · {len(positions)} vị thế USD-M\n"
                    f"Trong đêm: {state['changes']} thay đổi, {state['deferred']} thông báo tạm hoãn, "
                    f"{state['degraded']} lần đồng bộ có lỗi.")
            active = 0
            for row in db.execute("SELECT body FROM state WHERE name LIKE 'alert:%'"):
                alert = json.loads(row["body"])
                if alert["severity"] != "NORMAL":
                    active += 1
            body += f"\nCòn {active} cảnh báo đang mở. Xem /status và /positions."
            if self.config.notify:
                enqueue(db, "morning:" + state["night"], "WATCH", body[:3700], now)
        Store.write(db, "sleep", state)

    def read_status(self):
        with self.store.transaction() as db:
            return Store.read(db, "sync", {}), Store.read(db, "positions", {})

    def mutate_position(self, action, symbol, side, owner, now, baseline=None, *, expected_lifecycle=None):
        amount = number(baseline) if baseline is not None else None
        if amount is not None and amount <= 0:
            raise ValueError("Risk must be positive USDT")
        with self.lock, self.store.transaction() as db:
            positions = Store.read(db, "positions", {})
            ident = key(symbol, side)
            position = positions.get(ident)
            if not position:
                raise ValueError("Vị thế không tồn tại")
            if expected_lifecycle is not None and position["id"] != expected_lifecycle:
                raise ValueError("Vòng đời vị thế đã thay đổi. Mở lại /positions.")
            if action != "release" or expected_lifecycle is not None:
                status = Store.read(db, "sync", {})
                if (not self.ready or not status.get("source_ok")
                        or now - status.get("at", 0) > self.config.stale * 1000
                        or position["quality"] != "VALID"):
                    raise ValueError("Vị thế chưa được đối soát")
                if action == "risk" and not position["adopted"]:
                    raise ValueError("Cần adopt vị thế trước")
            if action == "adopt":
                position["adopted"] = True
            elif action == "release":
                position["adopted"] = False
            if amount is not None:
                old = position["risk"]
                if old is not None and number(old) != amount:
                    sample_at = position.get("last_observation_at", position["row"].get("anchor"))
                    start_segment(position, now, "INITIAL_RISK_CHANGED", sample_at=sample_at)
                    values = giveback_metrics(position, self.config)
                    position.setdefault("metrics", {}).update({
                        name: str(value) if hasattr(value, "is_finite") else value
                        for name, value in values.items()
                    })
                position["risk"] = str(amount.normalize())
            Store.write(db, "positions", positions)
            Store.decision(db, now, dict(action=action, owner=owner, id=position["id"],
                                         segment=position["segment"], baseline=position["risk"]))
            return position

    def ack(self, alert_id, owner, now):
        with self.store.transaction() as db:
            return acknowledge(db, alert_id, owner, now)
