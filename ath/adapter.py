class DryRunExchange:
    """Offline exchange with durable receipts independent of the ATH ledger."""

    def __init__(self, connection, *, timeout_after_accept=False):
        self.db = connection
        self.timeout_after_accept = timeout_after_accept
        self.db.execute("CREATE TABLE IF NOT EXISTS receipt (client_id TEXT PRIMARY KEY)")
        self.db.execute("CREATE TABLE IF NOT EXISTS submission (client_id TEXT NOT NULL)")
        self.db.commit()

    def submit_market(self, client_id, symbol, side, quantity):
        with self.db:
            receipt = self.db.execute("INSERT OR IGNORE INTO receipt VALUES (?)", (client_id,))
            if receipt.rowcount == 0:
                return "ACCEPTED"
            self.db.execute("INSERT INTO submission VALUES (?)", (client_id,))
        if self.timeout_after_accept:
            raise TimeoutError("Simulated timeout after acceptance")
        return "ACCEPTED"

    def lookup(self, client_id):
        receipt = self.db.execute("SELECT 1 FROM receipt WHERE client_id = ?", (client_id,))
        return "ACCEPTED" if receipt.fetchone() else None
