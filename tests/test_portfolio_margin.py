import io
import json
import unittest
from unittest.mock import Mock
from decimal import Decimal
from urllib.parse import urlsplit, parse_qs

from portfolio_margin import PortfolioMarginReader


class PortfolioMarginTests(unittest.TestCase):
    def test_signed_get_and_open_position_mapping(self):
        rows = [
            {"symbol": "BTCUSDT", "positionAmt": "-0.059", "positionSide": "BOTH",
             "unRealizedProfit": "1.25", "liquidationPrice": "81234.5", "entryPrice": "44000.0",
             "markPrice": "44426.62", "leverage": "20", "updateTime": 1000},
            {"symbol": "SOLUSDT", "positionAmt": "1", "positionSide": "LONG",
             "unRealizedProfit": "0", "liquidationPrice": "0"},
            {"symbol": "BNBUSDT", "positionAmt": "1", "positionSide": "LONG",
             "unRealizedProfit": "0"},
            {"symbol": "ETHUSDT", "positionAmt": "0", "positionSide": "BOTH"},
        ]
        transport = Mock(side_effect=[
            io.BytesIO(b'{"serverTime":12345}'),
            io.BytesIO(json.dumps(rows).encode()),
        ])
        result = PortfolioMarginReader("fixture-key", "fixture-secret", open_url=transport).fetch_positions()
        request = transport.call_args.args[0]
        url = urlsplit(request.full_url)
        self.assertEqual((request.get_method(), url.netloc, url.path),
                         ("GET", "papi.binance.com", "/papi/v1/um/positionRisk"))
        self.assertEqual(parse_qs(url.query)["timestamp"], ["12345"])
        self.assertIn("signature", parse_qs(url.query))
        self.assertEqual(len(result), 3)
        self.assertIn('Contracts: <code>0.059</code>', result[0].detail())
        self.assertIn('Liquidation Price: <b>81234</b>', result[0].detail())
        self.assertIn('Entry Price: <code>44000</code>', result[0].detail())
        self.assertIn('Position Value: <code>2621 USDT</code>', result[0].detail())
        self.assertIn('Leverage: <code>20x</code>', result[0].detail())
        self.assertIn('Trade Opened: <code>N/A</code>', result[0].detail())
        self.assertIn("📉 <b>BTCUSDT</b>", result[0].detail())
        self.assertIn("🟢 PnL: <b>+1 USDT</b>", result[0].detail())
        for position in result[1:]:
            self.assertIn('Liquidation Price: <b>N/A</b>', position.detail())
        self.assertEqual((result[0].side, result[0].quantity, result[0].unrealized_pnl),
                         ("SHORT", Decimal("0.059"), Decimal("1.25")))

    def test_portfolio_balance_uses_account_endpoint_and_handles_empty_available(self):
        transport = Mock(side_effect=[
            io.BytesIO(b'{"serverTime":12345}'),
            io.BytesIO(json.dumps({
                "accountEquity": "500.49", "totalAvailableBalance": "",
                "accountInitialMargin": "35.2", "accountMaintMargin": "10.6",
                "accountStatus": "<NORMAL>",
            }).encode()),
        ])
        balance = PortfolioMarginReader("fixture-key", "fixture-secret", open_url=transport).fetch_balance()
        self.assertEqual(urlsplit(transport.call_args.args[0].full_url).path, "/papi/v1/account")
        self.assertEqual(balance.equity, Decimal("500.49"))
        self.assertIsNone(balance.available)
        self.assertIn("<b>500 USD</b>", balance.detail())
        self.assertIn("<b>N/A</b>", balance.detail())
        self.assertIn("&lt;NORMAL&gt;", balance.detail())
