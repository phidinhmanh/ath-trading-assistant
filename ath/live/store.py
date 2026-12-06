"""SQLite persistence for monitoring, separate from the Dry Run ledger."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3


class Store:
    def __init__(self, root):
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "monitor.sqlite"
        with self.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS state (name TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY, at INTEGER NOT NULL, body TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS fills (
                    symbol TEXT NOT NULL, trade_id TEXT NOT NULL, body TEXT NOT NULL,
                    PRIMARY KEY(symbol,trade_id)
                );
                CREATE TABLE IF NOT EXISTS outbox (
                    id TEXT PRIMARY KEY, severity TEXT NOT NULL, body TEXT NOT NULL,
                    status TEXT NOT NULL, due INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    receipt TEXT, error TEXT
                );
            """)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def read(db, key, default=None):
        row = db.execute("SELECT body FROM state WHERE name=?", (key,)).fetchone()
        return json.loads(row["body"]) if row else default

    @staticmethod
    def write(db, key, body):
        db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, json.dumps(body, sort_keys=True)))

    @staticmethod
    def decision(db, now, body):
        db.execute("INSERT INTO decisions(at,body) VALUES (?,?)", (now, json.dumps(body, sort_keys=True)))
