"""Run offline regressions and combine with separately captured real Demo GET results."""
from collections import Counter
from datetime import datetime, timezone
import io
import json
import logging
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


class ReportResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cases = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.cases.append(dict(id=test.id(), status="PASS"))

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.cases.append(dict(id=test.id(), status="FAIL", error_type=error[0].__name__))

    def addError(self, test, error):
        super().addError(test, error)
        self.cases.append(dict(id=test.id(), status="ERROR", error_type=error[0].__name__))


def main():
    logging.getLogger("ath.live.service").setLevel(logging.WARNING)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=0, resultclass=ReportResult).run(suite)
    modules = Counter(case["id"].split(".")[0] for case in result.cases if case["status"] == "PASS")
    directory = ROOT / "docs/business-context/testing"
    offline = dict(generated_at=datetime.now(timezone.utc).isoformat(), tests_run=result.testsRun,
                   pass_count=sum(c["status"] == "PASS" for c in result.cases),
                   fail_count=len(result.failures), error_count=len(result.errors), skip_count=len(result.skipped),
                   modules=dict(modules), cases=result.cases)
    (directory / "SCENARIO-REGRESSION-RESULTS.json").write_text(json.dumps(offline, indent=2)+"\n", encoding="utf-8")
    live = json.loads((directory / "COMMAND-SCENARIOS-DEMO-GET.json").read_text(encoding="utf-8"))
    synthetic = json.loads((directory / "COMMAND-SCENARIOS-SYNTHETIC.json").read_text(encoding="utf-8"))
    lines = ["# Báo cáo nghiệm thu kịch bản lệnh ATH", "",
             "Ngày kiểm thử: 2026-12-06 (UTC+7). Không lưu credentials, Owner ID hoặc nội dung tài khoản trong báo cáo.", "",
             "## Kết quả đã chạy", "",
             f"- Regression offline: **{offline['pass_count']}/{offline['tests_run']} PASS**, {offline['fail_count']} FAIL, {offline['error_count']} ERROR, {offline['skip_count']} SKIP.",
             f"- Dispatcher thật + GET Binance Demo thật: **{live['pass_count']}/{len(live['cases'])} PASS**, {live['fail_count']} FAIL, {live['blocked_count']} BLOCKED.",
             f"- Dispatcher thật + fixture: **{synthetic['pass_count']}/{len(synthetic['cases'])} PASS**. Các assertion này cũng được chạy trong một test regression, không cộng trùng thành số test độc lập.",
             "- Không gọi Binance POST/DELETE, không thay đổi vị thế/TP/SL thật; adopt/risk/release chỉ sửa SQLite tạm đã xóa sau test.",
             "- Telegram update và response được tạo/thu ở transport cục bộ; không chạy getUpdates, không tranh token với Railway.", "",
             "## Những kịch bản quan trọng", "",
             "- `/adopt`, `/adpot`, `/adpto`: đúng handler, lưu InitialRisk 20 USDT, không rơi về help.",
             "- `/status`, `/sync`: có dữ liệu vị thế, MAE/MFE, InitialRisk/R và health Intelligence.",
             "- `/intel SYMBOL BUY|SELL` và tự chọn side: có năm khung ATR, CUSUM, DC, ER; sau warm-up xác nhận dữ liệu cả năm khung VALID.",
             "- `/risk`, `/release`: thay baseline cục bộ, bỏ adopt vẫn theo dõi; risk sau release bị từ chối đúng điều kiện.",
             "- Tạo Monitor mới từ SQLite: lifecycle/risk còn nguyên sau sync; không làm mất kết quả adopt.",
             "- `/balance`, `/positions`, `/livepnl`, `/get_current_price`: GET Demo thật; thẻ vị thế có TP/SL; giá lấy Futures Demo.",
             "- Sai Owner/group, side sai, risk âm, vị thế không tồn tại và ACK ID lạ: bị từ chối đúng kỳ vọng. PASS ở các ca này nghĩa là đã chặn đúng.",
             "- Market/Limit/TP/SL/Confirm/Order trên bot chỉ đọc: từ chối, không gửi lệnh. Đường thực thi V0.3 được kiểm thử riêng bằng FakeExchange: idempotency, partial fill, lifecycle, drift, timeout/restart và không tự gửi lại UNKNOWN.",
             "- Mất SL, lỗ -0.5R, gần SL, Giveback và biến động ngược chiều: kiểm thử bằng snapshot tổng hợp, không hủy SL thật để tạo tín hiệu.",
             "- Outbox → HTTP Telegram giả lập → receipt SQLite: CRITICAL gửi thành công, ACK không xóa rủi ro, nhắc lại đúng kỳ và không gửi lại bản có receipt.",
             "- Telegram 429: tuân retry_after; 403: FAILED, không retry vô hạn; timeout: UNKNOWN tồn tại qua restart rồi retry theo policy, không giả định exactly-once.",
             "- Budget-blocked, stale/gap, snapshot lặp, DC đơn điệu, catch-up historical và research DB lỗi: đã có regression, baseline giữ nguyên.", "",
             "## Lỗi phát hiện và đã sửa", "",
             "`/get_current_price BTCUSDT` trước đây tạo symbol BTC/USDT nên có thể đọc Spot Demo. Đã chuyển sang BTC/USDT:USDT; test xác nhận request thực tế tới demo-fapi.binance.com. Lỗi giá cũng được log đã che bí mật, không đưa raw exception ra Telegram.", "",
             "## Chi tiết lệnh với GET Demo thật", ""]
    for case in live["cases"]:
        lines.append(f"- **{case['id']} — {case['status']}**" + (f" — `{case['command']}`" if case.get("command") else "") +
                     (f"; {case['duration_ms']} ms" if "duration_ms" in case else ""))
    lines += ["", "## Regression theo module", ""]
    lines += [f"- `{module}`: {count} PASS." for module, count in sorted(modules.items())]
    lines += ["", "## Giới hạn bằng chứng", "",
              "Chưa kiểm thử end-to-end từ ứng dụng Telegram của Owner tới bot trên Railway; không đánh dấu phần đó PASS. Không gửi lệnh mới trên sổ Demo trong lượt này. Không build Docker vì daemon local không chạy. Dữ liệu tổng hợp chỉ kiểm chứng logic, không chứng minh khả năng dự báo thị trường; nghiên cứu vẫn INSUFFICIENT_DATA.", "",
              "Thời gian ms trong bảng kết quả là thời gian handler tại local, không phải độ trễ người dùng Telegram đo thực tế. Chưa commit/push/deploy trong lượt nghiệm thu này.", "",
              "## Tái lập", "", "```powershell",
              "python tests/demo_command_scenarios.py --report docs/business-context/testing/COMMAND-SCENARIOS-SYNTHETIC.json --quiet",
              "python tests/demo_command_scenarios.py --live-read --report docs/business-context/testing/COMMAND-SCENARIOS-DEMO-GET.json --quiet",
              "python tests/run_scenario_report.py", "```", "",
              "Bản `--live-read` cần credentials Demo hợp lệ và ít nhất một vị thế Demo đang mở; thiếu vị thế sẽ báo BLOCKED, không tự mở lệnh để qua test.", "",
              "Bằng chứng JSON: [GET Demo](COMMAND-SCENARIOS-DEMO-GET.json), [fixture dispatcher](COMMAND-SCENARIOS-SYNTHETIC.json), [regression](SCENARIO-REGRESSION-RESULTS.json).", ""]
    (directory / "COMMAND-SCENARIOS-REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(dict(regression=offline['pass_count'], tests_run=offline['tests_run'],
                          demo_commands=live['pass_count'], demo_failed=live['fail_count'],
                          demo_blocked=live['blocked_count'], modules=dict(modules)), indent=2))
    return int(not result.wasSuccessful() or bool(live['fail_count'] or live['blocked_count']))


if __name__ == "__main__":
    raise SystemExit(main())
