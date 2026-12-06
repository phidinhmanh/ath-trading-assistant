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
        self.research_cache = {}
        self.research_recent = deque()
        self.research_used = self.research_requests = 0
        self.research_reserve = config.weight
        self.research_cursor = 0

    def read(self, host, path, params, weight, *, signed=False, refresh=True, channel="baseline", timeout=8):
        if (type(weight) is not int or weight <= 0 or channel not in {"baseline", "research"}
                or not 0 < timeout <= (2 if channel == "research" else 8)):
            raise SourceError("INVALID_READ_CHANNEL_OR_TIMEOUT")
        if channel == "research" and (signed or path != "/fapi/v1/markPriceKlines"):
            raise SourceError("INVALID_RESEARCH_READ")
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
        if channel == "research":
            intel = self.config.intelligence
            while self.research_recent and now - self.research_recent[0][0] >= 60:
                self.research_recent.popleft()
            cap = min(intel.research_weight_cap, int(self.config.weight * Decimal(intel.research_budget_fraction)))
            minute_cap = min(intel.research_minute_cap, int(self.config.weight_minute * Decimal(intel.research_budget_fraction)))
            if (not intel.enabled or self.config.environment != "demo" or signed
                    or path != "/fapi/v1/markPriceKlines"
                    or self.research_requests >= intel.research_request_cap
                    or self.research_used + weight > cap
                    or sum(cost for _, cost in self.research_recent) + weight > minute_cap
                    or self.research_reserve > self.config.weight
                    or used_minute + weight + self.research_reserve > self.config.weight_minute):
                raise SourceError("RESEARCH_BUDGET")
        if self.used + weight > self.config.weight or used_minute + weight > self.config.weight_minute:
            raise SourceError("WEIGHT_BUDGET")
        self.used += weight
        self.recent.append((now, weight))
        self.server_weight = (reported + weight, report_time)
        if channel == "research":
            self.research_used += weight
            self.research_requests += 1
            self.research_recent.append((now, weight))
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
            with self.reader._open(request, timeout=timeout) as response:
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
                return self.read(host, path, params, weight, signed=True, refresh=False,
                                 channel=channel, timeout=timeout)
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
                entry = optional(row.get("entryPrice"))
                if entry is not None and entry > 0:
                    rows[ident]["entry"] = str(entry)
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
        self.research_used = self.research_requests = 0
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
        if self.config.intelligence.enabled and self.config.environment == "demo":
            try:
                self.collect_research(event, anchors)
            except Exception:
                # Optional research must not discard a successfully collected baseline.
                event["research"] = dict(candles={}, errors={"fetch": "RESEARCH_ERROR"}, weight=self.research_used,
                                         requests=self.research_requests, cutoff=event["at"])
        return event

    def collect_research(self, event, anchors):
        """Best effort after baseline reads; never writes baseline errors or candles."""
        from .intelligence.config import INTERVALS
        intel, cutoff = self.config.intelligence, event["at"]
        result = event["research"] = dict(candles={}, errors={}, weight=0, requests=0, cutoff=cutoff)
        symbols = sorted({row["symbol"] for row in (event["positions"] or {}).values()})
        # Worst-case next collection including trades pagination and time/retry reserve.
        self.research_reserve = 5 + (80 if symbols else 0) + 20 + 5 + 5 * self.config.history_pages * len(anchors) + 2 * len(symbols) + 20
        result.update(reserve=self.research_reserve, cycle_budget=self.config.weight)
        tasks = []
        for symbol in symbols:
            result["candles"][symbol] = {}
            for timeframe, interval in INTERVALS.items():
                if timeframe == "1m":
                    continue
                key = ("demo", symbol, "MARK_PRICE", timeframe)
                cached = self.research_cache.get(key, [])
                closed = [c for c in cached if c[0] + interval <= cutoff]
                result["candles"][symbol][timeframe] = closed
                if not closed or closed[-1][0] != (cutoff // interval - 1) * interval:
                    tasks.append((symbol, timeframe, interval, key))
        if event["errors"] or event["positions"] is None:
            result["errors"]["fetch"] = "BASELINE_PRIORITY"
            return
        if tasks:
            symbol, timeframe, interval, key = tasks[self.research_cursor % len(tasks)]
            self.research_cursor += 1
            try:
                raw = self.read("https://fapi.binance.com", "/fapi/v1/markPriceKlines",
                                dict(symbol=symbol, interval=timeframe, limit=intel.max_candles + 1,
                                     endTime=cutoff - 1), 2, channel="research", timeout=2)
                rows = [[int(c[0]), c[2], c[3], c[4]] for c in raw if int(c[6]) < cutoff]
                from .intelligence.engine import closed_rows
                closed_rows(rows, interval, cutoff)
                self.research_cache[key] = rows[-intel.max_candles:]
                result["candles"][symbol][timeframe] = self.research_cache[key]
            except (SourceError, ValueError, ArithmeticError, KeyError, TypeError, IndexError) as exc:
                result["errors"][symbol + ":" + timeframe] = str(exc) if isinstance(exc, SourceError) else "RESEARCH_SHAPE"
                if isinstance(exc, SourceError) and str(exc) == "RESEARCH_BUDGET":
                    result["errors"]["budget"] = "RESEARCH_BUDGET"
        result.update(weight=self.research_used, requests=self.research_requests)
