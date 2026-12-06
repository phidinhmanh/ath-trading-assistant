import argparse
from contextlib import closing, contextmanager
from decimal import DecimalException
import json
from pathlib import Path
import sqlite3
import sys

from .adapter import DryRunExchange
from .config import Config
from .orders import OrderManager
from .storage import Store, executor_lock
from .telegram import handle_update


@contextmanager
def application(config, root, *, timeout_after_accept=False):
    with executor_lock(config.account):
        state = root / config.account
        state.mkdir(parents=True, exist_ok=True)
        with (closing(sqlite3.connect(state / "ledger.sqlite")) as ledger,
              closing(sqlite3.connect(state / "exchange.sqlite")) as exchange_db):
            manager = OrderManager(config, Store(ledger),
                                   DryRunExchange(exchange_db, timeout_after_accept=timeout_after_accept))
            manager.reconcile()
            yield manager


def main():
    parser = argparse.ArgumentParser(description="ATH offline Dry Run via JSON lines")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        with application(Config.load(args.config), args.state_dir) as manager:
            for line in sys.stdin:
                try:
                    update = json.loads(line)
                except ValueError:
                    print(json.dumps({"error": "Invalid JSON"}), flush=True)
                    continue
                print(json.dumps(handle_update(update, manager)), flush=True)
    except (OSError, RuntimeError, sqlite3.Error, KeyError, ValueError, TypeError, DecimalException) as exc:
        print(f"ATH startup failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
