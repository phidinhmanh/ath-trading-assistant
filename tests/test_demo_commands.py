import unittest
from demo_command_scenarios import run_commands


class DemoCommandDispatcherTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_only_commands_through_real_dispatcher(self):
        report = await run_commands()
        failures = [r for r in report["cases"] if r["status"] != "PASS"]
        self.assertEqual(failures, [])
        self.assertGreaterEqual(report["pass_count"], 30)
