# Tiêu chí nghiệm thu và Test Case

- Status: proposed
- Nguồn: tổng hợp đề xuất người dùng cung cấp ngày 2026-12-05; chưa phê duyệt.
- Execution status: toàn bộ case NOT RUN; chưa có file test thực thi. TC là ID kịch bản tài liệu.

Nhóm TRADE là characterization của mã cũ để phát hiện khác biệt, không phải chuẩn nghiệp vụ cần giữ. Nhóm ATH là tiêu chí mục tiêu chờ duyệt. Không lấy lint tài liệu làm kết quả pass các case.

## TC-TRADE-001-N — Hiện trạng: mọi nhánh mở gọi đóng toàn tài khoản
- Rule: BR-TRADE-001
- Given/When/Then: Đọc/mô phỏng close trả True rồi mở BTC: ghi nhận có truy vấn và đóng cả ETH theo mã cũ.
- Open questions: OQ-001
- Feature: F-03
- Invariants: INV-003
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-TRADE-001-F — Nhánh lỗi: Hiện trạng: mọi nhánh mở gọi đóng toàn tài khoản
- Rule: BR-TRADE-001
- Given/When/Then: Cho close trả False: ghi nhận nhánh hiện tại có thể vẫn mở; báo sai khác với ATH, không coi là nghiệp vụ phải giữ.
- Failure scenarios: FS-03; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-TRADE-002-N — Hiện trạng: đơn vị và bước cố định
- Rule: BR-TRADE-002
- Given/When/Then: Giá cố định: market dùng USDT/giá, limit dùng coin, full dùng số dư × leverage × 0.99/giá, bước 0.001 khi có adjust.
- Open questions: OQ-002
- Feature: F-02
- Invariants: INV-002
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-TRADE-002-F — Nhánh lỗi: Hiện trạng: đơn vị và bước cố định
- Rule: BR-TRADE-002
- Given/When/Then: Đưa lượng dưới 0.001 và symbol có filter khác: ghi nhận lượng 0 hoặc nguy cơ sàn từ chối; không giả định đã tuân filters.
- Failure scenarios: FS-02; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-TRADE-003-N — Hiện trạng: bảo vệ thủ công và vị thế đầu tiên
- Rule: BR-TRADE-003
- Given/When/Then: Mô phỏng hai vị thế: start_sl dùng phần tử đầu và hủy lệnh symbol; market không tự tạo stop.
- Open questions: OQ-003
- Feature: F-07
- Invariants: INV-010
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-TRADE-003-F — Nhánh lỗi: Hiện trạng: bảo vệ thủ công và vị thế đầu tiên
- Rule: BR-TRADE-003
- Given/When/Then: Đảo thứ tự danh sách giữa hai vòng trailing hoặc trả rỗng: ghi nhận đổi đích/lỗi; không gọi API thật.
- Failure scenarios: FS-07; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-TRADE-004-N — Hiện trạng: chưa kiểm quyền trong handler
- Rule: BR-TRADE-004
- Given/When/Then: Đọc handler và main: không có chặn User ID/Chat ID; danh sách symbol chỉ dùng tín hiệu văn bản.
- Open questions: OQ-004
- Feature: F-01
- Invariants: INV-017
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-TRADE-004-F — Nhánh lỗi: Hiện trạng: chưa kiểm quyền trong handler
- Rule: BR-TRADE-004
- Given/When/Then: Mô phỏng user không thuộc quyền với client giả: xác định đường có thể tới API; đánh dấu thiếu bảo vệ, không thử trên Live.
- Failure scenarios: FS-01; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-TRADE-005-N — Hiện trạng: client chung và cấu hình bộ nhớ
- Rule: BR-TRADE-005
- Given/When/Then: Khởi tạo tĩnh Testnet True, setters chỉ đổi SETTINGS; add/remove ghi symbols.
- Open questions: OQ-005
- Feature: F-04
- Invariants: INV-009
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-TRADE-005-F — Nhánh lỗi: Hiện trạng: client chung và cấu hình bộ nhớ
- Rule: BR-TRADE-005
- Given/When/Then: Mô phỏng tác vụ đang chạy rồi đổi client hoặc restart: ghi nhận rủi ro đổi đích/mất trạng thái; không coi là cách ly hợp lệ.
- Failure scenarios: FS-04; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-001-N — Phạm vi và vòng đời
- Rule: BR-ATH-001
- Given/When/Then: Có ETH và BTC: OPEN/REDUCE BTC không thay ETH; đóng và mở lại BTC có vòng đời mới.
- Open questions: OQ-001, OQ-029, OQ-030
- Feature: F-03
- Invariants: INV-003, INV-004, INV-012
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-001-F — Nhánh lỗi: Phạm vi và vòng đời
- Rule: BR-ATH-001
- Given/When/Then: Close timeout hoặc lịch sử thiếu: giữ unknown, không OPEN phụ thuộc; sự kiện vòng đời cũ không sửa vị thế mới.
- Failure scenarios: FS-03; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-002-N — Đơn vị, filters và giới hạn
- Rule: BR-ATH-002
- Given/When/Then: 100 USDT notional tại 50.000 cho 0.002 coin trước filters; margin 100 với 10x cho 0.02; cả market/limit tuân filters fixture bằng Decimal.
- Open questions: OQ-002, OQ-032, OQ-037
- Feature: F-02
- Invariants: INV-002, INV-005
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-002-F — Nhánh lỗi: Đơn vị, filters và giới hạn
- Rule: BR-ATH-002
- Given/When/Then: Sai đơn vị, quantity sau làm tròn dưới min, vượt giới hạn hoặc leverage lỗi: không gửi lệnh; giới hạn chưa cấu hình không tự suy đoán.
- Failure scenarios: FS-02; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-003-N — Adopt và chiến lược theo vị thế
- Rule: BR-ATH-003
- Given/When/Then: Chỉ adopt trong phạm vi/preset hợp lệ; nhiều vị thế độc lập; partial close cập nhật lượng bảo vệ; trader override ngừng bot sửa.
- Open questions: OQ-003, OQ-013, OQ-021, OQ-031, OQ-033, OQ-039
- Feature: F-05,FS-07,FS-12
- Invariants: INV-005, INV-010, INV-011, INV-014
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-003-F — Nhánh lỗi: Adopt và chiến lược theo vị thế
- Rule: BR-ATH-003
- Given/When/Then: Preset thiếu, SL bị hủy hoặc đổi preset chưa xác nhận: cảnh báo/chờ chính sách, không tự chọn preset hoặc ghi đè lệnh trader.
- Failure scenarios: FS-05,FS-07,FS-12; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-004-N — Quyền và Entry có chủ đích
- Rule: BR-ATH-004
- Given/When/Then: User ID và Chat ID Owner đúng, private chat, symbol hợp lệ: cho thao tác thuộc quyền; mọi handler dùng cùng chốt quyền.
- Open questions: OQ-004, OQ-007
- Feature: F-01
- Invariants: INV-001, INV-017
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-004-F — Nhánh lỗi: Quyền và Entry có chủ đích
- Rule: BR-ATH-004
- Given/When/Then: User đúng/chat sai, username giả, group/channel hoặc symbol ngoài allowlist: không gửi giao dịch hoặc tiết lộ dữ liệu; tin LONG/SHORT thường không mở lệnh.
- Failure scenarios: FS-01; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-005-N — Cách ly và recovery
- Rule: BR-ATH-005
- Given/When/Then: Tác vụ Testnet giữ tài khoản khi UI chọn Live; restart nạp dữ liệu và đối soát vị thế/lệnh/fill trước tiếp tục; SL sàn giữ nguyên.
- Open questions: OQ-005, OQ-023, OQ-030, OQ-034, OQ-035, OQ-038
- Feature: F-04,FS-08,FS-09,FS-11
- Invariants: INV-006, INV-009, INV-010, INV-016
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-005-F — Nhánh lỗi: Cách ly và recovery
- Rule: BR-ATH-005
- Given/When/Then: DB hỏng, mất lease, giá cũ hoặc reconnect lệch trạng thái: dừng đường không an toàn, không coi tài khoản trống, không replay lệnh mù.
- Failure scenarios: FS-04,FS-08,FS-09,FS-11; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-006-N — Secrets và cài đặt tái lập
- Rule: BR-ATH-006
- Given/When/Then: Mẫu env chỉ placeholder, cài sạch có phiên bản Python/dependency và log test Dry Run/Testnet; bằng chứng thu hồi do chủ khóa cung cấp đã che nhạy cảm.
- Open questions: OQ-006
- Feature: F-10
- Invariants: INV-015
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-006-F — Nhánh lỗi: Secrets và cài đặt tái lập
- Rule: BR-ATH-006
- Given/When/Then: Chưa xác minh khóa, cài lỗi hoặc phát hiện bí mật: không đánh dấu OQ-006 resolved; không chạy check.py hoặc dùng Live để thử.
- Failure scenarios: FS-10; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-007-N — Đầu mối thực thi duy nhất
- Rule: BR-ATH-007
- Given/When/Then: Nhiều exit intent cùng vòng đời được resolver chọn/gộp theo chính sách đã duyệt; Order Manager lưu intent/audit và kiểm quyền trước gọi sàn; quản lý partial fill theo thực tế.
- Open questions: OQ-027, OQ-028, OQ-029, OQ-035, OQ-040
- Feature: F-03,FS-06,FS-08,FS-09,FS-13
- Invariants: INV-004, INV-007, INV-008, INV-011, INV-013
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-007-F — Nhánh lỗi: Đầu mối thực thi duy nhất
- Rule: BR-ATH-007
- Given/When/Then: API đã nhận nhưng timeout, hai worker, TP/SL đồng thời hoặc DB ghi thất bại: không tạo lệnh trùng, không đảo chiều; pending limit chỉ chuyển quantity thực khớp cho Position Manager.
- Failure scenarios: FS-03,FS-06,FS-08,FS-09,FS-13; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-ATH-008-N — Rủi ro, nguồn giá và chế độ khẩn cấp
- Rule: BR-ATH-008
- Given/When/Then: Theo nguồn giá và preset đã duyệt, tính rủi ro sau ADD/leverage/margin đổi; không nới SL; giữ bảo vệ sàn khi Pause/Freeze theo chính sách được duyệt.
- Open questions: OQ-022, OQ-024, OQ-032, OQ-036, OQ-037, OQ-038
- Feature: F-07,FS-11,FS-14
- Invariants: INV-002, INV-005, INV-006, INV-010
- Status: NOT RUN; kiểm thử tương lai bằng client giả/Dry Run trước, Testnet sau khi được phép.

## TC-ATH-008-F — Nhánh lỗi: Rủi ro, nguồn giá và chế độ khẩn cấp
- Rule: BR-ATH-008
- Given/When/Then: SL thất bại, giá stale, vượt lỗ ngày hoặc kill switch chưa cấu hình: cảnh báo, không dùng dữ liệu cũ hay mặc định emergency close; retry hữu hạn theo tham số đã duyệt.
- Failure scenarios: FS-07,FS-11,FS-14; xem [danh mục sự cố](FAILURE-SCENARIOS.md).
- Status: NOT RUN; chưa có bằng chứng mã/kiểm thử.

## TC-V02-01 — Vòng đời qua khoảng trống polling

- Rule: BR-ATH-001
- Expected: Đọc fill đóng và mở lại cùng chiều giữa hai snapshot tạo vòng đời mới. Thiếu fill thì chặn adopt.
- Evidence: test mô phỏng trong tests/test_live_monitor.py.

## TC-V02-02 — InitialRisk do Owner nhập

- Rule: BR-ATH-003
- Expected: Đổi lượng tạo đoạn mới và xóa baseline hiện tại, giữ cực trị quan sát trong lịch sử.
- Evidence: test mô phỏng trong tests/test_live_monitor.py.

## TC-V02-03 — Nguồn mark price

- Rule: BR-ATH-008
- Expected: Coverage vẫn hợp lệ với CONTRACT_PRICE nhưng ATR Distance là UNKNOWN.
- Evidence: test mô phỏng trong tests/test_live_monitor.py.

## TC-V02-04 — COIN-M và lỗi từng vị thế

- Rule: BR-ATH-005
- Expected: Vị thế CM phát tín hiệu ngoài phạm vi. Một row hỏng không hủy row khác.
- Evidence: test mô phỏng trong tests/test_live_monitor.py.

## TC-V02-05 — Release, cảnh báo và ACK

- Rule: BR-ATH-003
- Expected: Release và ACK không làm mất cảnh báo Coverage nghiêm trọng.
- Evidence: test mô phỏng trong tests/test_live_monitor.py.

## TC-V02-06 — Chiều và đơn vị uniMMR

- Rule: BR-ATH-008
- Expected: Tắt ngưỡng khi đơn vị chưa xác minh. Giá trị ratio thấp hơn kích hoạt quy tắc đã chọn.
- Evidence: test mô phỏng trong tests/test_live_monitor.py.
