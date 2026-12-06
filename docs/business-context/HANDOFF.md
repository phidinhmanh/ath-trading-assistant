# Bàn giao hiện tại

## Cập nhật mới nhất — Intelligence P0, 2026-12-06

Đã triển khai BR-INTEL-001 và /intel, chỉ nghiên cứu trên Demo. [Hợp đồng/kiến trúc](strategies/ADVANCED-POSITION-INTELLIGENCE.md), [kiểm chứng](testing/INTELLIGENCE-P0.md). Research mặc định tắt; preset mới config/monitor-demo-research.json bật riêng và giữ policy alert Demo hiện tại. Snapshot research, transaction và tables tách khỏi decisions/Outbox baseline; không có cổng ghi lệnh trong module nghiên cứu.

87 tests PASS sau review health/format: BUDGET_BLOCKED/DEGRADED hiện rõ, counter giữ qua restart, timestamp theo zone. Giữ thuật toán DC và historical, thêm test chống kết luận sai từ review. Smoke Demo trước đó đọc đủ năm timeframe và render /intel thành công trên SQLite tạm. Replay baseline unchanged, nhưng dataset tổng hợp INSUFFICIENT_DATA. Chưa build image, triển khai Railway hoặc kiểm thử Telegram end-to-end trong lượt này. Bước tiếp theo: review diff, triển khai một bot Demo, chọn ATH_MONITOR_CONFIG=/app/config/monitor-demo-research.json và quan sát lâu dài trước khi đề xuất tín hiệu alert mới. Không dùng dataset một nhãn làm chứng nhận hiệu quả.

## V0.3 Demo Manual Execution

Đã triển khai Market, Limit, TP, SL, Confirm và Order Reconciliation qua adapter Demo riêng. Xem [quyết định và cách chạy](architecture/V0.3-DECISIONS.md). Đã kiểm tra Demo One-way và đọc thành công snapshot vị thế, lệnh thường, Algo cùng bộ lọc BTCUSDT. Chưa gửi lệnh Demo. Cần thông số cụ thể cho ca đặt thử và quan sát TP/SL sau khi đóng qua UI trước khi chuyển milestone.


## V0.2 Live Read Monitoring

Đã triển khai đồng bộ Binance chỉ đọc, lifecycle và baseline R, chỉ số và phân loại, Outbox, chính sách giờ ngủ, watchdog độc lập và replay. Đọc [quyết định và lệnh chạy](architecture/V0.2-DECISIONS.md). ATH V0.1 Dry Run vẫn có điểm chạy riêng. Sử dụng --monitor để chọn V0.2, mặc định shadow.

Kiểm chứng lần triển khai: 23 test đạt. Lint tài liệu đạt 0 lỗi và 0 cảnh báo. Demo trả HTTP 200 với snapshot đầy đủ, 0 vị thế mở và không có row lỗi. Replay fixture phát hiện 1 trên 1 sự kiện CRITICAL, lead time 4950 ms và P95 50 ms do fixture cung cấp. Một lần gửi nghiêm trọng trong giờ ngủ, 0 lần gửi thường. Không có Recovery được gửi trong cửa sổ fixture nên False Recovery Rate là N/A. Các số đo mô phỏng không đại diện cho Live.

Checkout hiện tại thiếu cặp khóa Portfolio Margin Live. Chưa xác minh nguồn PM, đơn vị uniMMR hoặc vòng đời trên vị thế Live và chưa bật thông báo. Trước khi chạy vận hành, cấu hình ngưỡng, ánh xạ severity, lịch gửi và bằng chứng replay rồi kiểm chứng trên tài khoản đích ở chế độ chỉ đọc. Không có giao dịch trong lượt kiểm chứng.


## ATH V0.1 Dry Run

Đã triển khai một luồng offline riêng qua ath/__main__.py. Bằng chứng Dry Run áp dụng cho các phần phân quyền, sizing, đối soát và chống trùng của BR-ATH-002, BR-ATH-004, BR-ATH-005 và BR-ATH-007. Trạng thái proposed của hợp đồng V1 giữ nguyên. Phạm vi khóa là các tiến trình cùng máy dùng chung thư mục tạm.

Kiểm chứng bằng python -B -m unittest discover -s tests -v với 6 ca đạt. Xem [hướng dẫn Dry Run](features/ath-dry-run.md) để chạy thử. Các TC tương lai của hợp đồng V1 vẫn theo dõi riêng.

## Bàn giao tài liệu trước V0.1

- Last updated: 2026-12-05
- Scope and current state: Hoàn thiện hợp đồng vận hành ATH theo yêu cầu người dùng, chỉ tài liệu. Năm BR-TRADE vẫn observed; tám BR-ATH và 17 INV vẫn proposed. Cả 40 OQ còn open. Chưa có policy tài chính được chủ dự án phê duyệt.
- Completed changes: Giữ các mục OQ-001–026 và bằng chứng, thêm OQ-027–040. Thêm BUSINESS-POLICY P01–P18, thiết kế Exit Aggregator/Conflict Resolver/Risk Engine/Order Manager, Feature Registry 16 nhóm, 26 case cho 13 rule và 14 nhóm failure scenarios. Cập nhật liên kết rule, index và roadmap mới. Không sửa mã, dependencies, credentials hoặc cấu hình giao dịch.
- In progress / next actions: Chốt P01–P18 và các OQ cần cho giai đoạn nền tảng, sau đó duyệt acceptance criteria. Không tiếp tục tăng feature vô hạn; bắt đầu phần độc lập khi hợp đồng tương ứng đủ rõ. Chỉ thêm Approved by cho nội dung thực sự được phê duyệt; implemented/verified cần bằng chứng riêng.
- Pending decisions and blockers: OQ-001–040; đặc biệt exit priority/quantity, nguồn giá, stale/retry/lease, partial fill, Kill Switch, quyền với lệnh trader, pending limit, DB failure và multi-instance. OQ-006 vẫn chờ bằng chứng khóa và cài sạch, không resolved từ đề xuất xử lý.
- Verification: Lint và kiểm tra truy vết ghi dưới đây. Toàn bộ TC/FS nghiệp vụ NOT RUN; không chạy bot.py/check.py, không import mã giao dịch, không cài dependencies, không gọi Telegram/Binance hoặc giao dịch Live/Testnet.
- Read next: [Policy](BUSINESS-POLICY.md), [hợp đồng](rules/ath-contract.md), [thiết kế thực thi](architecture/EXIT-EXECUTION.md), [registry](FEATURE-REGISTRY.md), [test cases](testing/ACCEPTANCE-CRITERIA.md), [câu hỏi](OPEN-QUESTIONS.md).

## Trước → sau

Trước: 26 câu hỏi và luồng quản lý mục tiêu tổng quát. Sau: 40 câu hỏi; mọi rule có case bình thường và lỗi; feature có liên kết rule/OQ/INV/TC và dependency. Roadmap bản đề xuất mới đổi số phiên bản so với bản cũ, không thể hiện giai đoạn đã hoàn thành. Hành vi phần mềm giữ nguyên.

Ví dụ mục tiêu chưa triển khai: TP yêu cầu giảm 25% trong khi Profit Guard yêu cầu đóng hết BTC. Hai chiến lược không gửi riêng hai lệnh; resolver áp dụng chính sách chờ duyệt, risk gate kiểm lượng và Order Manager là đầu mối gửi. Nếu timeout sau gửi thì đối soát thay vì gửi lại; ETH không bị tác động.

## Kiểm tra cấu trúc tài liệu

Lệnh chạy từ gốc dự án: python C:/Users/Manh/.agents/skills/business-context-keeper/scripts/lint_context.py --strict. Kết quả: 15 file kiến thức, 13 quy tắc, 40 câu hỏi, 0 lỗi, 0 cảnh báo, exit 0. Đây không phải kiểm thử an toàn giao dịch.

## Kiểm tra truy vết

Script Python đọc Markdown (không import ứng dụng), kiểm tra: 40 OQ tuần tự và open; mỗi trong 13 rule có TC bình thường/lỗi; 16 feature; registry tham chiếu đủ 40 OQ và 17 INV; các TC được tham chiếu đều tồn tại trong tài liệu, tổng 26 case. Kết quả PASS. Script kiểm tra bản chụp OQ byte-for-byte chưa chạy được vì snapshot tạm không còn ở lần gọi sau; không tuyên bố đã xác minh bằng hash. Nội dung các mục cũ được giữ trong thao tác chèn, chỉ cập nhật hướng dẫn xác nhận phía cuối file.

## Giới hạn

Chưa kiểm chứng API hiện hành, trạng thái khóa, tài khoản/margin mode, dependencies, cơ chế fencing thực tế hoặc hiệu quả chiến lược. Kiến trúc là proposed, chưa phải ADR accepted; không chọn backend/TTL/ngưỡng tài chính thay chủ dự án. Test case tài liệu chưa phải bộ test chạy được. Không commit/push. Kiểm tra Git chỉ thấy README.vi.md và docs/ chưa được theo dõi từ các lượt viết tài liệu; không có diff file đã theo dõi.

## Dọn legacy — 2026-12-06

Owner yêu cầu loại mã legacy và commit toàn bộ thay đổi hiện tại. Đã bỏ đường ghi cũ, settings.json, /settings và /listsymbols; giữ điểm vào chỉ đọc và Demo riêng. README.md là hướng dẫn tiếng Việt hiện hành, README.vi.md chuyển hướng. LICENSE Apache 2.0 giữ nguyên, NOTICE ghi nguồn gốc. Tiến trình bot đang chạy vẫn dùng phiên bản đã nạp trước thay đổi, cần restart có kiểm soát để nạp mã mới. Không thay đổi .env hoặc trạng thái SQLite.
