from contextlib import contextmanager
from pathlib import Path
import sqlite3
from tempfile import gettempdir


@contextmanager
def executor_lock(account):
    directory = Path(gettempdir()) / "ath-dry-run-locks"
    directory.mkdir(exist_ok=True)
    connection = sqlite3.connect(directory / f"{account}.sqlite", timeout=0)
    try:
        try:
            connection.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise RuntimeError("Cannot acquire Dry Run executor lock") from exc
        yield
    finally:
        connection.close()


class Store:
    def __init__(self, connection):
        self.db = connection
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS intent (
                key TEXT PRIMARY KEY, payload TEXT NOT NULL,
                client_id TEXT NOT NULL UNIQUE, quantity TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY, intent_key TEXT NOT NULL,
                status TEXT NOT NULL, recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)

    def get(self, key):
        return self.db.execute("SELECT * FROM intent WHERE key = ?", (key,)).fetchone()

    def pending(self):
        return self.db.execute(
            "SELECT * FROM intent WHERE status IN ('SUBMITTING', 'UNKNOWN')"
        ).fetchall()

    def record(self, key, status, *, payload=None, client_id=None, quantity=None):
        with self.db:
            if payload is None:
                self.db.execute("UPDATE intent SET status = ? WHERE key = ?", (status, key))
            else:
                self.db.execute("INSERT INTO intent VALUES (?, ?, ?, ?, ?)",
                                (key, payload, client_id, quantity, status))
            self.db.execute("INSERT INTO audit (intent_key, status) VALUES (?, ?)", (key, status))
