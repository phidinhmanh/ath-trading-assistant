"""Budgeted GET-only Binance source. Replay supplies the same snapshot format."""
from collections import deque
from decimal import Decimal
import hmac
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

from portfolio_margin import PortfolioMarginReader
from .metrics import number, optional
from .positions import key


class SourceError(ValueError):
    pass


class BinanceSource:
    def __init__(self, reader: PortfolioMarginReader, config, *, clock=time.monotonic):
        self.reader = reader
        self.config = config
        self.clock = clock
        self.offset = None
        self.offset_at = 0
        self.blocked_until = 0
        self.block_reason = None
        self.used = 0
        self.recent = deque()
        self.server_weight = (0, float("-inf"))
        self.cache = {}
        self.cm = (None, None)

    def read(self, host, path, params, weight, *, signed=False, refresh=True):
        now = self.clock()
        if now < self.blocked_until:
            raise SourceError(self.block_reason)
        if signed and (self.offset is None or now - self.offset_at >= 300):
            start = self.clock()
            data = self.read("https://api.binance.com", "/api/v3/time", {}, 1)
            self.offset_at = self.clock()
            self.offset = int(data["serverTime"]) + int((self.offset_at - start) * 500)
        now = self.clock()
        while self.recent and now - self.recent[0][0] >= 60:
            self.recent.popleft()
        reported, report_time = self.server_weight
        used_minute = max(sum(cost for _, cost in self.recent),
                          reported if now - report_time < 60 else 0)
        if self.used + weight > self.config.weight or used_minute + weight > self.config.weight_minute:
            raise SourceError("WEIGHT_BUDGET")
        self.used += weight
        self.recent.append((now, weight))
        self.server_weight = (reported + weight, report_time)
        query = dict(params)
        if signed:
            query.update(timestamp=self.exchange_time(), recvWindow=5000)
        encoded = urlencode(query)
        headers = {}
        if signed:
            sig = hmac.digest(self.reader._secret.encode(), encoded.encode(), "sha256").hex()
            encoded += "&signature=" + sig
            headers["X-MBX-APIKEY"] = self.reader._key
        request = Request(host + path + ("?" + encoded if encoded else ""), headers=headers)
        try:
            with self.reader._open(request, timeout=8) as response:
                weight_header = getattr(response, "headers", {}).get("X-MBX-USED-WEIGHT-1M")
                if weight_header and weight_header.isdecimal():
                    self.server_weight = (int(weight_header), self.clock())
                return json.load(response)
        except HTTPError as exc:
            if exc.code in (429, 418):
                delay = optional(exc.headers.get("Retry-After", ""))
                if delay is None or delay <= 0:
                    delay = Decimal(60 if exc.code == 429 else 3600)
                self.blocked_until = self.clock() + float(delay)
                exc.close()
                self.block_reason = "BINANCE_RATE_LIMIT" if exc.code == 429 else "BINANCE_IP_BANNED"
                raise SourceError(self.block_reason) from None
            try:
                code = json.load(exc).get("code")
            except (ValueError, AttributeError):
                code = None
            finally:
                exc.close()
            if code == -1021 and signed and refresh:
                self.offset = None
                return self.read(host, path, params, weight, signed=True, refresh=False)
            raise SourceError(f"BINANCE_HTTP_{exc.code}") from None
        except (URLError, TimeoutError, ValueError):
            raise SourceError("BINANCE_SOURCE_ERROR") from None

    def exchange_time(self):
        return self.offset + int((self.clock() - self.offset_at) * 1000)

    def private(self, path, weight, **params):
        return self.read("https://papi.binance.com", f"/papi/v1/{path}", params, weight, signed=True)

    def trades(self, symbol, start, end):
        # This endpoint accepts a bounded time window. A full last page is not proof of completeness.
        if start > end or end - start >= 7 * 86_400_000:
            return None
        history = {}
        page_start = start
        for _ in range(self.config.history_pages):
            page = self.private("um/userTrades", 5, symbol=symbol, startTime=page_start,
                                endTime=end, limit=1000)
            if not isinstance(page, list):
                return None
            for trade in page:
                tid, stamp = int(trade["id"]), int(trade["time"])
                if not page_start <= stamp <= end:
                    return None
                if tid in history and history[tid] != trade:
                    return None
                history[tid] = trade
            if len(page) < 1000:
                return [dict(t, time=int(t["time"])) for t in sorted(history.values(),
                         key=lambda t: (int(t["time"]), int(t["id"]))) if int(t["time"]) >= start]
            last = max(int(t["time"]) for t in page)
            if last <= page_start:
                return None
            page_start = last
        return None

    @staticmethod
    def parse_positions(raw):
        rows, bad, complete = {}, [], isinstance(raw, list)
        for row in raw if isinstance(raw, list) else []:
            symbol = row.get("symbol") if isinstance(row, dict) else None
            try:
                amount = number(row["positionAmt"])
                if not amount:
                    continue
                mode = row["positionSide"]
                side = ("LONG" if amount > 0 else "SHORT") if mode == "BOTH" else mode
                if not isinstance(symbol, str) or not symbol or side not in {"LONG", "SHORT"}:
                    raise ValueError
                ident = key(symbol, side)
                if ident in rows:
                    bad.append(ident)
                    continue
                rows[ident] = dict(symbol=symbol, side=side, mode=mode, quantity=str(abs(amount)),
                                   pnl=str(number(row["unRealizedProfit"])), mark=row.get("markPrice"))
            except (KeyError, ValueError, ArithmeticError, TypeError):
                if symbol:
                    mode = row.get("positionSide")
                    bad.append(key(symbol, mode) if mode in {"LONG", "SHORT"} else symbol)
                else:
                    complete = False
        rows = {k: v for k, v in rows.items() if k not in bad and v["symbol"] not in bad}
        return rows, bad, complete

    @staticmethod
    def parse_orders(rows):
        result = []
        for row in rows:
            kind = row.get("orderType") or row.get("type")
            if not kind:
                raise SourceError("ORDER_SHAPE_UNKNOWN")
            if kind not in {"STOP", "STOP_MARKET", "TRAILING_STOP_MARKET"}:
                continue
            whole = row.get("closePosition") in (True, "true")
            mode = row["positionSide"]
            if mode not in {"BOTH", "LONG", "SHORT"} or row["side"] not in {"BUY", "SELL"}:
                raise SourceError("ORDER_SHAPE_UNKNOWN")
            # A correctly directed Hedge-mode close cannot increase the other leg.
            safe = whole or row.get("reduceOnly") in (True, "true") or mode in {"LONG", "SHORT"}
            if not safe:
                safe = False if row.get("reduceOnly") in (False, "false") else None
            qty = optional(row.get("quantity", row.get("origQty")))
            filled = optional(row.get("executedQty"))
            if filled is None and row.get("algoStatus") == "NEW":
                filled = Decimal(0)
            remaining = str(max(qty - filled, 0)) if qty is not None and filled is not None else None
            result.append(dict(symbol=row["symbol"], side=row["side"], mode=mode, type=kind,
                               whole=whole, safe=safe, remaining=remaining,
                               working=row.get("workingType"), trigger=row.get("triggerPrice", row.get("stopPrice"))))
        return result

    def candles(self, symbol, now):
        bucket = now // 60_000
        if symbol in self.cache and self.cache[symbol][0] == bucket:
            return self.cache[symbol][1]
        raw = self.read("https://fapi.binance.com", "/fapi/v1/markPriceKlines",
                        dict(symbol=symbol, interval="1m", limit=self.config.min_candles + 1), 2)
        candles = [[int(r[0]), r[2], r[3], r[4]] for r in raw if int(r[6]) < now]
        self.cache[symbol] = (bucket, candles)
        return candles

    def collect(self, anchors):
        self.used = 0
        event = dict(at=self.exchange_time() if self.offset is not None else int(time.time() * 1000),
                     positions=None, orders=None, account=None,
                     cm=None, candles={}, fills={}, errors={})
        def attempt(name, fn):
            try:
                return fn()
            except (SourceError, KeyError, ValueError, ArithmeticError, TypeError, IndexError) as exc:
                event["errors"][name] = str(exc) if isinstance(exc, SourceError) else "SOURCE_SHAPE"
                return None
        raw = attempt("positions", lambda: self.private("um/positionRisk", 5))
        if raw is not None:
            event["at"] = self.exchange_time()
            event["positions"], event["bad_positions"], event["positions_complete"] = self.parse_positions(raw)
        if event["positions"]:
            def orders():
                normal = self.private("um/openOrders", 40)
                algo = self.private("um/algo/openAlgoOrders", 40)
                return self.parse_orders(normal + algo)
            event["orders"] = attempt("orders", orders)
        event["account"] = attempt("account", lambda: self.private("account", 20))
        if self.cm[0] is None or self.clock() - self.cm[0] >= 120:
            def cm():
                rows = self.private("cm/positionRisk", 5)
                if not isinstance(rows, list):
                    raise SourceError("CM_SHAPE")
                return any(number(row["positionAmt"]) != 0 for row in rows)
            self.cm = (self.clock(), attempt("cm", cm))
        event["cm"] = self.cm[1]
        if event["positions"] is not None:
            for symbol, anchor in sorted(anchors.items()):
                event["fills"][symbol] = attempt("fills:" + symbol,
                    lambda: self.trades(symbol, anchor + 1, event["at"]))
            for symbol in sorted({row["symbol"] for row in event["positions"].values()}):
                candles = attempt("candles:" + symbol, lambda: self.candles(symbol, event["at"]))
                if candles is not None:
                    event["candles"][symbol] = candles
        return event
