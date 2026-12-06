"""Pinned, signed USD-M Futures Demo transport."""
from collections import deque
import hmac
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from ath.live.adapters import BinanceSource, SourceError
from ath.live.metrics import number, optional
from portfolio_margin import NoRedirect

DEMO_HOST = "https://demo-fapi.binance.com"
CONDITIONAL = {"STOP_MARKET", "TAKE_PROFIT_MARKET"}
ENTRY = {"MARKET", "LIMIT"}


class Rejected(ValueError):
    pass


class UnknownResult(RuntimeError):
    pass


class DemoSource(BinanceSource):
    """Reuse read normalization, pagination, budgets and candle cache."""

    def __init__(self, key, secret, monitor_config, config, *, transport=None, clock=time.monotonic):
        if not key or not secret:
            raise ValueError("Both Binance Demo credentials are required")
        self._key = key
        self._secret = secret
        self._open = transport or build_opener(NoRedirect()).open
        super().__init__(self, monitor_config, clock=clock)
        self.execution_config = config
        self.order_times = deque()
        self.order_headers = {}
        self.filters = {}
        self.resume_at = 0
        self.exchange_limits = {}

    def read(self, host, path, params, weight, *, signed=False, refresh=True, channel="baseline", timeout=8):
        # Base implementation asks for server time and candles. Route them to Demo too.
        if path == "/api/v3/time":
            path = "/fapi/v1/time"
        if not path.startswith(("/fapi/v1/", "/fapi/v2/", "/fapi/v3/")):
            raise SourceError("Unsupported Demo path")
        return super().read(DEMO_HOST, path, params, weight, signed=signed, refresh=refresh,
                            channel=channel, timeout=timeout)

    def private(self, path, weight, **params):
        routes = {
            "um/positionRisk": "/fapi/v3/positionRisk",
            "um/openOrders": "/fapi/v1/openOrders",
            "um/algo/openAlgoOrders": "/fapi/v1/openAlgoOrders",
            "um/userTrades": "/fapi/v1/userTrades",
            "account": "/fapi/v3/account",
            "position_mode": "/fapi/v1/positionSide/dual",
            "order": "/fapi/v1/order",
            "algo": "/fapi/v1/algoOrder",
        }
        if path == "cm/positionRisk":
            return []  # USD-M Demo only.
        return self.read(DEMO_HOST, routes[path], params, weight, signed=True)

    def rules(self, symbol):
        cached = self.filters.get(symbol)
        if cached and self.clock() - cached[0] < 300:
            return cached[1]
        info = self.read(DEMO_HOST, "/fapi/v1/exchangeInfo", {}, 1)
        for item in info.get("rateLimits", []):
            interval = (item.get("interval"), item.get("intervalNum"))
            if item.get("rateLimitType") == "ORDERS" and interval in {("SECOND", 10), ("MINUTE", 1)}:
                self.exchange_limits[10 if interval == ("SECOND", 10) else 60] = int(item["limit"])
        rule = next((row for row in info["symbols"] if row["symbol"] == symbol), None)
        if not rule or rule["status"] != "TRADING" or rule.get("quoteAsset") != "USDT":
            raise Rejected("Symbol unavailable for USDT Demo trading")
        filters = {entry["filterType"]: entry for entry in rule["filters"]}
        self.filters[symbol] = (self.clock(), filters)
        return filters

    def fresh_state(self, symbol):
        self.used = 0
        mode = self.private("position_mode", 30)
        rows = self.private("um/positionRisk", 5, symbol=symbol)
        orders = self.private("um/openOrders", 1, symbol=symbol)
        algo = self.private("um/algo/openAlgoOrders", 1, symbol=symbol)
        if (not isinstance(mode, dict) or type(mode.get("dualSidePosition")) is not bool
                or not all(isinstance(value, list) for value in (rows, orders, algo))
                or any(not isinstance(item, dict) or item.get("symbol") != symbol
                       for sequence in (rows, orders, algo) for item in sequence)):
            raise Rejected("Demo position or open order snapshot is incomplete")
        mark = self.read(DEMO_HOST, "/fapi/v1/premiumIndex", dict(symbol=symbol), 1)
        positions = [r for r in rows if number(r["positionAmt"]) != 0]
        if len(positions) > 1:
            raise Rejected("Cannot identify exactly one One-way position")
        return dict(hedge=mode["dualSidePosition"], position=positions[0] if positions else None,
                    orders=orders, algo=algo, mark=mark["markPrice"],
                    exchange_at=self.exchange_time(), filters=self.rules(symbol))

    def _order_budget(self):
        now = self.clock()
        if now < max(self.resume_at, self.blocked_until):
            raise Rejected("Demo order rate limit is cooling down")
        if self.offset is None or now - self.offset_at >= 300:
            self.offset = int(self.read(DEMO_HOST, "/fapi/v1/time", {}, 1)["serverTime"])
            self.offset_at = self.clock()
        while self.order_times and now - self.order_times[0] >= 60:
            self.order_times.popleft()
        for seconds, configured in ((10, self.execution_config.order_limit_10s),
                                    (60, self.execution_config.order_limit_1m)):
            limit = min(configured, self.exchange_limits.get(seconds, configured))
            seen, stamp = self.order_headers.get(seconds, (0, float("-inf")))
            local = sum(now - sent < seconds for sent in self.order_times)
            projected = seen + sum(sent > stamp for sent in self.order_times) if now - stamp < seconds else 0
            if max(local, projected) >= limit:
                raise Rejected("Demo order rate limit reached")

    def _headers(self, response):
        for seconds, field in ((10, "X-MBX-ORDER-COUNT-10S"), (60, "X-MBX-ORDER-COUNT-1M")):
            value = response.headers.get(field, "")
            if value.isdecimal():
                self.order_headers[seconds] = (int(value), self.clock())

    def check_order_budget(self):
        self._order_budget()

    def submit(self, payload, client_id):
        kind = payload["type"]
        if kind in ENTRY:
            if "triggerPrice" in payload or "closePosition" in payload or "quantity" not in payload:
                raise Rejected("Invalid regular order payload")
            path, params = "/fapi/v1/order", dict(payload, newClientOrderId=client_id)
        elif kind in CONDITIONAL:
            if ("quantity" in payload or "reduceOnly" in payload
                    or payload.get("closePosition") != "true" or "triggerPrice" not in payload):
                raise Rejected("Invalid Algo protection payload")
            path = "/fapi/v1/algoOrder"
            params = dict(payload, clientAlgoId=client_id, algoType="CONDITIONAL")
        else:
            raise Rejected("Unsupported Demo order type")
        self._order_budget()
        params.update(timestamp=self.exchange_time(), recvWindow=5000)
        encoded = urlencode(params)
        signature = hmac.digest(self._secret.encode(), encoded.encode(), "sha256").hex()
        request = Request(DEMO_HOST + path, data=(encoded + "&signature=" + signature).encode(),
                          headers={"X-MBX-APIKEY": self._key,
                                   "Content-Type": "application/x-www-form-urlencoded"}, method="POST")
        self.order_times.append(self.clock())
        try:
            with self._open(request, timeout=8) as response:
                self._headers(response)
                order = json.load(response)
                if not isinstance(order, dict) or (
                    (order.get("clientAlgoId") if kind in CONDITIONAL else order.get("clientOrderId"))
                    != client_id
                ):
                    raise UnknownResult("Demo did not return the expected client ID")
                return order
        except HTTPError as exc:
            with exc:
                self._headers(exc)
                try:
                    code = json.load(exc).get("code")
                except (ValueError, AttributeError):
                    code = None
                if code == -1015 or exc.code in (418, 429):
                    delay = optional(exc.headers.get("Retry-After")) or (3600 if exc.code == 418 else 60)
                    self.resume_at = self.clock() + max(float(delay), 1)
                    if exc.code == 418:
                        self.blocked_until = self.resume_at
                        self.block_reason = "BINANCE_IP_BANNED"
                if code in {-1006, -1007} or exc.code in (408, 418, 429) or exc.code >= 500 or code is None:
                    raise UnknownResult("Demo response did not confirm the outcome") from None
                raise Rejected(f"Binance Demo rejected order ({code})") from None
        except (URLError, TimeoutError, ValueError, OSError) as exc:
            raise UnknownResult("Demo transport outcome unknown") from exc

    def lookup(self, intent):
        if intent["kind"] in CONDITIONAL:
            order = self.private("algo", 1, clientAlgoId=intent["id"])
            child = order.get("actualOrderId")
            if child and str(child).isdigit() and int(child) > 0:
                order["child"] = self.private("order", 1, symbol=intent["symbol"], orderId=child)
            return order
        return self.private("order", 1, symbol=intent["symbol"], origClientOrderId=intent["id"])
