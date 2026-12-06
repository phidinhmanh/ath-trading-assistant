# Ngữ cảnh nghiệp vụ

Purpose: Ghi nhận cách bot Telegram điều khiển giao dịch Binance Futures và những điểm cần chủ dự án xác nhận.
Docs language: vi

- [Giao diện Telegram và Trade Plan Demo](features/TELEGRAM-TRADING-UX.md).

- [Advanced Position Intelligence P0 — BR-INTEL-001](strategies/ADVANCED-POSITION-INTELLIGENCE.md).
- [Bằng chứng Intelligence P0](testing/INTELLIGENCE-P0.md).

- [Policy thông báo Demo V1, kiểm chứng và cách bật](testing/DEMO-NOTIFICATIONS-V1.md).

Đây là bộ tài liệu Tier 2, đối chiếu mã nguồn ngày 2026-12-05 và bổ sung đề xuất ATH do người dùng cung cấp cùng ngày. BR-TRADE là hành vi `observed`; BR-ATH và INV là yêu cầu `proposed`, chưa được phê duyệt hoặc triển khai. Chỉ bổ sung tài liệu; hành vi phần mềm giữ nguyên. Không dùng hành vi observed làm yêu cầu đúng mặc định.

- [Hướng dẫn dự án](../../README.vi.md): cài đặt, cấu hình, lệnh và giới hạn.
- [Quy tắc giao dịch](rules/trading.md): kích thước lệnh, đóng vị thế, quyền điều khiển, bảo vệ và môi trường.
- [Luồng vận hành](features/trade-flow.md): từ Telegram đến Binance, các nhánh lỗi và ví dụ.
- [Câu hỏi cần xác nhận](OPEN-QUESTIONS.md).
- [Bàn giao và kiểm chứng](HANDOFF.md).
- [Định hướng ATH và mô hình trạng thái tài liệu](PRODUCT-VISION.md).
- [8 quy tắc ATH đề xuất và tiêu chí nghiệm thu](rules/ath-contract.md).
- [17 bất biến đề xuất](TRADING-INVARIANTS.md).
- [Luồng quản lý ATH mục tiêu](features/ath-management.md).
- [Quyết định triển khai và hướng dẫn chạy V0.2](architecture/V0.2-DECISIONS.md).
- [Quyết định và cách chạy V0.3 Demo](architecture/V0.3-DECISIONS.md).
- [Lộ trình đề xuất](ROADMAP.md).
- [Thuật toán giám sát vị thế V0.2](strategies/V0.2-MONITORING-ALGORITHMS.md).
- [Business Policy V1.0 chờ xác nhận](BUSINESS-POLICY.md): P01–P18 và tình trạng khóa.
- [Feature Registry](FEATURE-REGISTRY.md): 16 nhóm feature cùng dependency và truy vết.
- [Hướng dẫn chạy ATH V0.1 Dry Run](features/ath-dry-run.md).
- [Kiến trúc tổng thể V1 và phạm vi V0.1](architecture/SYSTEM-OVERVIEW.md).

- [Thiết kế Exit Conflict Resolver và Order Manager](architecture/EXIT-EXECUTION.md).
- [Acceptance Criteria và 26 Test Case](testing/ACCEPTANCE-CRITERIA.md).
- [14 nhóm Failure Scenarios](testing/FAILURE-SCENARIOS.md).

Giữ một kho kiến thức tại đây, không tạo bản OPEN-QUESTIONS thứ hai ở docs/. Thiết kế kiến trúc mới là proposed; chưa chốt schema, backend hoặc tham số chiến lược. Các luồng được gộp trong ath-management để tránh lặp nội dung. Chưa có ADR accepted vì chưa có quyết định được duyệt. Phạm vi câu hỏi hiện tại là OQ-001 đến OQ-040; bước tiếp theo ưu tiên chốt policy và tiêu chí theo giai đoạn thay vì tiếp tục mở rộng feature.

## Phạm vi

Đã khảo sát README, bot.py, check.py, settings.json và requirements.txt. Chưa kiểm chứng kết nối Telegram/Binance, độ tương thích thư viện, chế độ tài khoản hedge/one-way, chất lượng khớp lệnh, triển khai máy chủ hay khả năng sinh lời. Không đọc hoặc sao chép nội dung .env. Chưa tìm thấy bộ kiểm thử tự động hoặc đặc tả nghiệp vụ được phê duyệt.

## Duy trì tài liệu

Khi đổi hành vi, cập nhật quy tắc và liên kết nguồn tương ứng; ghi ngày rà soát. Chỉ đổi thành `confirmed` khi có người phê duyệt, ngày và nguồn xác nhận. Không tái sử dụng ID; không xóa quy tắc cũ khi thay thế. Không đưa khóa API hoặc dữ liệu tài khoản vào tài liệu.

- [Phạm vi bot cũ sau rà soát](features/legacy-containment.md).
