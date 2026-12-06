"""Independent heartbeat observer. This process never polls Telegram updates."""
import argparse
import json
import os
import socket
from pathlib import Path
import subprocess
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from uuid import uuid4

from portfolio_margin import NoRedirect
from ath.storage import executor_lock
from .alerts import claim, enqueue, recover_delivery, settle
from ath.telegram_format import mono_entities, round_display_numbers
from .config import Config
from .store import Store


def boot_identifier():
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        current = time.monotonic()
        if os.name == "nt":
            try:
                raw = subprocess.check_output(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                     "(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')"],
                    text=True, timeout=5, stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                ).strip()
                if raw:
                    return raw
            except (OSError, subprocess.SubprocessError):
                pass
        return "boot-unverified:" + str(int(current))


class Heartbeat:
    def __init__(self, root):
        self.path = Path(root) / "heartbeat.json"
        self.session = uuid4().hex
        self.boot = boot_identifier()
        self.counter = 0

    def write(self, ready):
        self.counter += 1
        data = dict(session=self.session, boot=self.boot, counter=self.counter,
                    monotonic=time.monotonic(), utc=datetime.now(timezone.utc).isoformat(), ready=ready)
        temp = self.path.with_name(f"heartbeat-{self.session}.tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(self.path)


class Observer:
    def __init__(self, stale, *, clock=time.monotonic):
        self.clock, self.stale = clock, stale
        self.identity = None
        self.last = clock()
        self.lost = False

    def check(self, data):
        now = self.clock()
        if isinstance(data, dict) and all(k in data for k in ("boot", "session", "counter", "monotonic")):
            identity = (data["boot"], data["session"], data["counter"])
            age = now - data["monotonic"]
            if identity != self.identity and 0 <= age <= self.stale:
                self.identity, self.last = identity, now - age
        lost = now - self.last >= self.stale
        if lost != self.lost:
            self.lost = lost
            return "HEARTBEAT_LOST" if lost else "HEARTBEAT_RECOVERED"
        return None


def send(token, chat, body):
    body = round_display_numbers(body)
    entities = [entity.to_dict() for entity in mono_entities(body)]
    request = Request(f"https://api.telegram.org/bot{token}/sendMessage",
                      data=urlencode(dict(chat_id=chat, text=body, entities=json.dumps(entities))).encode())
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            return dict(receipt=json.load(response)["result"]["message_id"])
    except HTTPError as exc:
        try:
            retry = json.load(exc).get("parameters", {}).get("retry_after")
        except (ValueError, AttributeError):
            retry = None
        return dict(code=exc.code, retry_after=retry)
    except URLError as exc:
        if isinstance(exc.reason, (ConnectionRefusedError, socket.gaierror)):
            return dict(code=503)
        return dict(code=None)
    except (TimeoutError, ValueError, KeyError):
        return dict(code=None)


def main():
    from dotenv import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    args.state = args.state or Path(".ath-demo" if args.demo else ".ath-live")
    config = Config.load(args.config)
    if not config.notify:
        token = chat = None
    else:
        token = os.environ["TELEGRAM_DEMO_BOT_TOKEN" if args.demo else "TELEGRAM_BOT_TOKEN"]
        if args.demo and token == os.getenv("TELEGRAM_BOT_TOKEN"):
            parser.error("Demo watchdog requires a separate token")
        chat = os.environ["TELEGRAM_OWNER_CHAT_ID"]
    with executor_lock("demo-watchdog" if args.demo else "live-watchdog"):
        store = Store(args.state)
        observer = Observer(config.stale)
        with store.transaction() as db:
            is_demo = Store.read(db, "demo_account_binding") is not None
            is_live = Store.read(db, "account_binding") is not None
            if not ((args.demo and is_demo and not is_live) or (not args.demo and is_live and not is_demo)):
                parser.error("Start the matching monitor before running its watchdog")
            observer.lost = bool(Store.read(db, "watchdog_lost", False))
        path = args.state / "heartbeat.json"
        recover_delivery(store, time.time_ns() // 1_000_000, True)
        while True:
            now = time.time_ns() // 1_000_000
            try:
                event = observer.check(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, TypeError):
                event = observer.check(None)
            if event:
                with store.transaction() as db:
                    Store.write(db, "watchdog_lost", observer.lost)
                    Store.decision(db, now, dict(action=event, scope="WATCHDOG"))
                    if config.notify:
                        enqueue(db, "watchdog:" + uuid4().hex, "CRITICAL",
                                ("🔴 ATH đã mất tín hiệu giám sát. Kiểm tra bot và dữ liệu vị thế trực tiếp trên Binance."
                                 if event == "HEARTBEAT_LOST"
                                 else "🟢 ATH đã nhận lại tín hiệu giám sát. Dùng /status để kiểm tra dữ liệu vị thế."), now)
            if config.notify:
                rows = claim(store, config, now, watchdog=True)
                if rows:
                    settle(store, rows, now, **send(token, chat, "\n\n".join(r["body"] for r in rows)))
            time.sleep(min(config.poll, 10))


if __name__ == "__main__":
    main()
