import json
import logging
import os
import unittest
from unittest.mock import patch

from ath.diagnostics import log_failure, redact


class DiagnosticsTests(unittest.TestCase):
    def test_exchange_message_keeps_reason_but_hides_credentials(self):
        text = ('binance GET https://demo-fapi.binance.com/fapi/v3/account?'
                'timestamp=123&signature=signed-value 451 '
                '{"code":0,"msg":"Service unavailable from a restricted location"} '
                'X-MBX-APIKEY: fixture-key token="unknown-token"')
        with patch.dict(os.environ, {"BINANCE_TESTNET_API_KEY": "fixture-key"}):
            logger = logging.getLogger("diagnostics-test")
            with self.assertLogs(logger, "ERROR") as logs:
                log_failure(logger, RuntimeError(text), operation="/balance", environment="demo")
        line = logs.output[0]
        for secret in ("fixture-key", "signed-value", "unknown-token"):
            self.assertNotIn(secret, line)
        payload = json.loads(line.split("ATH failure: ", 1)[1])
        self.assertEqual(payload["http_status_hint"], "451")
        self.assertIn("restricted location", payload["message"])
        self.assertEqual(payload["endpoints"], ["demo-fapi.binance.com/fapi/v3/account"])

    def test_nested_causes_and_frames_remain_useful(self):
        try:
            try:
                raise OSError("DNS resolution failed")
            except OSError as cause:
                raise RuntimeError("Exchange unavailable") from cause
        except RuntimeError as error:
            with self.assertLogs("diagnostics-test", "ERROR") as logs:
                log_failure(logging.getLogger("diagnostics-test"), error)
        self.assertIn("DNS resolution failed", logs.output[0])
        self.assertIn("test_diagnostics.py", logs.output[0])

    def test_telegram_url_and_header_redaction(self):
        result = redact("https://api.telegram.org/bot123456:ABC_example/getUpdates Authorization: 'Bearer hidden'")
        self.assertNotIn("ABC_example", result)
        self.assertNotIn("Bearer hidden", result)
