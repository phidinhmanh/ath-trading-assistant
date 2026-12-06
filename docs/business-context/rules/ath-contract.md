# Hợp đồng nghiệp vụ ATH đề xuất

Nguồn chung: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
Các tiêu chí dưới đây là yêu cầu nghiệm thu tương lai, không phải kết quả test đã chạy.

## BR-ATH-001 — Phạm vi và hành động vị thế
- Status: proposed
- Rule: Quản lý độc lập theo environment + account_id + symbol + position_side và mã vòng đời riêng. Phân biệt OPEN, ADD, REDUCE, CLOSE, REVERSE. Không đóng toàn tài khoản trước lệnh mới; chỉ dọn lệnh thuộc quyền quản lý. Đảo chiều One-way cần xác nhận; thao tác mở phụ thuộc phải dừng nếu đóng lỗi hoặc chưa rõ trạng thái.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: BR-TRADE-001; OQ-001, OQ-009, OQ-011, OQ-012
- Acceptance criteria: Có Long ETH, yêu cầu mở BTC: ETH giữ nguyên. Đóng BTC timeout: không gửi OPEN phụ thuộc trước khi đối soát. Đóng rồi mở lại BTC: mã vòng đời mới.
- Test cases: TC-ATH-001-N, TC-ATH-001-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-001-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-029, OQ-030, OQ-040; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-002 — Đơn vị, làm tròn và giới hạn
- Status: proposed
- Rule: Market và Limit mặc định USDT Notional. Margin hoặc Coin Quantity chỉ khi ghi rõ đơn vị. Tính bằng Decimal và exchange filters cho giá/lượng. Có giới hạn leverage, margin, notional, exposure; Full Balance tắt mặc định. Đặt leverage bắt buộc thất bại phải chặn lệnh phụ thuộc. Giá trị giới hạn còn chờ quyết định.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: BR-TRADE-002; OQ-002
- Acceptance criteria: Giá 50.000, notional 100 USDT cho lượng thô 0,002 BTC; margin 100 USDT với 10x cho lượng thô 0,02 BTC. Kiểm tra filter trước gửi. Lệnh vượt giới hạn hoặc leverage lỗi không được gửi.
- Test cases: TC-ATH-002-N, TC-ATH-002-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-002-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-032, OQ-037; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-003 — Tiếp quản và quản lý thoát lệnh
- Status: proposed
- Rule: Auto Detect vị thế từ Binance/Telegram; Auto Adopt chỉ trong phạm vi và preset đã bật. Hỗ trợ Auto SL, Multi TP, Partial Close, Breakeven, Trailing và Profit Guard theo chiến lược. Bám định danh vị thế, không chọn phần tử đầu tiên; giữ TP/SL thủ công nếu chưa có quyền tiếp quản. Không tự ADD; trader được giành lại quản lý.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: BR-TRADE-003; OQ-003, OQ-007, OQ-008, OQ-009, OQ-010, OQ-013, OQ-014, OQ-015, OQ-016, OQ-017, OQ-018, OQ-019, OQ-020, OQ-021, OQ-025
- Acceptance criteria: Hai symbol có preset khác nhau không chia sẻ Peak PnL. Trader giảm một phần: cập nhật lượng bảo vệ còn lại, không đóng vượt vị thế. Manual override: bot ngừng sửa lệnh thuộc quyền trader.
- Test cases: TC-ATH-003-N, TC-ATH-003-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-003-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-027, OQ-029, OQ-030, OQ-031, OQ-032, OQ-033, OQ-037, OQ-039, OQ-040; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-004 — Quyền điều khiển
- Status: proposed
- Rule: Giai đoạn đầu chỉ Owner trong Private Chat, kiểm tra User ID và Chat ID cho mọi handler. Owner đổi môi trường và cấu hình rủi ro. Áp dụng symbol allowlist cho mọi đường đặt lệnh qua bot. Chưa hỗ trợ channel/group hoặc tự thực thi tín hiệu văn bản mặc định.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: BR-TRADE-004; OQ-004, OQ-007
- Acceptance criteria: User ID đúng nhưng Chat ID sai: không gọi giao dịch hay tiết lộ tài khoản. Tin LONG/SHORT thường không mở lệnh. Symbol ngoài allowlist bị từ chối ở market, limit và mọi nhánh khác.
- Test cases: TC-ATH-004-N, TC-ATH-004-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-004-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-036; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-005 — Cách ly môi trường và khôi phục
- Status: proposed
- Rule: Live và Testnet có credentials, client, storage, runtime/strategy state riêng. Chuyển Live cần xác nhận; thông báo ghi rõ môi trường. Đổi giao diện không thay tài khoản của tác vụ đang chạy. Lưu bền vững cấu hình và trạng thái; startup/reconnect phải đối soát sàn trước gửi lệnh. Dừng bot không tự đóng vị thế hoặc hủy SL trên sàn.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: BR-TRADE-005; OQ-005, OQ-023, OQ-026
- Acceptance criteria: Trailing Testnet đang chạy, chọn Live: tác vụ cũ không gọi Live. Restart với dữ liệu cũ: không gửi lệnh trước đối soát; SL trên sàn được giữ.
- Test cases: TC-ATH-005-N, TC-ATH-005-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-005-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-028, OQ-030, OQ-034, OQ-035, OQ-038; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-006 — Thông tin xác thực và môi trường kiểm thử
- Status: proposed
- Rule: Secrets ở biến môi trường; .env.example chỉ có placeholder. Chuẩn hóa dependencies, xác minh Python bằng cài đặt sạch, có Dry Run, unit và integration test; check.py không thuộc automated test. Không dùng Live để kiểm thử. Thu hồi khóa cũ cần bằng chứng từ người quản lý khóa, không coi xóa mã là đã xử lý.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: OQ-006
- Acceptance criteria: Quét mã/tài liệu không có khóa thật; mẫu env không có bí mật. Cài sạch và test có kết quả ghi nhận. Trạng thái thu hồi vẫn pending cho tới khi chủ khóa xác nhận.
- Test cases: TC-ATH-006-N, TC-ATH-006-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-006-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-006; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-007 — Thực thi, quyền sở hữu lệnh và audit
- Status: proposed
- Rule: Mỗi ý định giao dịch cần định danh chống trùng và audit log không chứa secrets. API timeout đưa thao tác vào trạng thái chưa xác định; truy vấn/đối soát trước khi quyết định thử lại. Phân biệt lệnh bot/trader; chỉ sửa hoặc hủy khi có quyền. Đóng giao dịch chỉ sau đối soát xác nhận, phối hợp TP/SL để không mở ngược vị thế.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: OQ-001, OQ-021, OQ-025, OQ-026
- Acceptance criteria: Sàn nhận lệnh nhưng phản hồi timeout: truy vấn tìm lệnh đã có, không tạo lệnh thứ hai. TP/SL cùng kích hoạt không làm đảo chiều; audit liên kết ý định, order và vòng đời.
- Test cases: TC-ATH-007-N, TC-ATH-007-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-007-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-027, OQ-028, OQ-029, OQ-030, OQ-031, OQ-033, OQ-034, OQ-035, OQ-040; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).


## BR-ATH-008 — Chính sách rủi ro và sự cố
- Status: proposed
- Rule: Không tự nới SL tăng rủi ro. SL bị thiếu/hủy ngoài hệ thống phải được phát hiện và cảnh báo, tái lập chỉ trong quyền được cấp. Lỗi đặt SL thử lại có giới hạn theo chính sách chờ duyệt; không mặc định thanh lý. Mất kết nối giữ bảo vệ trên sàn. Khi vượt lỗ ngày, đề xuất chặn Entry qua bot và cảnh báo, không tự đóng mặc định.
- Source: Đề xuất ATH do người dùng cung cấp trong phiên làm việc ngày 2026-12-05; chưa phê duyệt nghiệp vụ.
- Verification: gap — chưa có kiểm thử hành vi cho hợp đồng ATH.
- Implementation status: chưa triển khai theo hợp đồng; mã cũ không được mặc định đáp ứng.
- Verification status: chưa chạy kiểm thử; tiêu chí bên dưới chờ chủ dự án duyệt.
- Last reviewed: 2026-12-05
- Related rules / decisions: OQ-017, OQ-018, OQ-022, OQ-023, OQ-024, OQ-025
- Acceptance criteria: Trader ADD làm tăng rủi ro: tính lại mà không tự nới SL. Đặt SL lỗi: cảnh báo và không lặp vô hạn; hành động khẩn cấp chỉ theo chính sách đã xác nhận. Không có dữ liệu tài khoản phải coi là unknown, không phải rỗng.
- Test cases: TC-ATH-008-N, TC-ATH-008-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-ATH-008-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).
- Operational questions: OQ-027, OQ-031, OQ-032, OQ-033, OQ-034, OQ-036, OQ-037, OQ-038, OQ-039; [thiết kế thực thi](../architecture/EXIT-EXECUTION.md), [Feature Registry](../FEATURE-REGISTRY.md).

