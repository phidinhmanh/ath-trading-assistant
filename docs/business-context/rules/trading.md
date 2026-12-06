# Quy tắc giao dịch được quan sát

Tất cả mục dưới đây là hành vi hiện có, chưa được phê duyệt làm hợp đồng nghiệp vụ. Nguồn đường dẫn tính từ gốc dự án.

## BR-TRADE-001 — Mở lệnh có tác động toàn tài khoản
- Status: superseded
- Superseded by: Đường legacy đã bị loại theo yêu cầu Owner ngày 2026-12-06; xem ../features/legacy-containment.md. Nội dung dưới đây chỉ mô tả lịch sử.
- Rule: Trước khi mở lệnh thị trường, giới hạn hoặc toàn vốn, bot cố đóng mọi vị thế hiện có; việc đóng thất bại không luôn ngăn mở lệnh mới.
- Source: bot.py: place_order, buy_limit, sell_limit, buy_full, sell_full, close_all_positions_core.
- Verification: gap — đối chiếu tĩnh; chưa thử lỗi đóng hoặc khớp lệnh.
- Implementation: `bot.py`
- Last reviewed: 2026-12-06
- Exceptions / boundaries: Không đảm bảo chỉ một vị thế; không có giao dịch nguyên tử, không dọn hết lệnh chờ và lệnh đóng không truyền reduceOnly. Nhánh full vẫn cố đóng khi tính được lượng không dương.
- Open questions: OQ-001
- Acceptance criteria: Đặc tả hồi quy hiện trạng, không phải phê duyệt: truy vết mọi nhánh mở lệnh tới close_all_positions_core; mô phỏng đóng trả False để ghi nhận nhánh vẫn tiếp tục. Thay đổi mục tiêu được nghiệm thu theo BR-ATH-001 sau khi duyệt. Chưa có test tự động chạy cho tiêu chí này.
- Test cases: TC-TRADE-001-N, TC-TRADE-001-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-TRADE-001-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).


## BR-TRADE-002 — Đơn vị kích thước phụ thuộc loại lệnh
- Status: superseded
- Superseded by: Đường legacy đã bị loại theo yêu cầu Owner ngày 2026-12-06; xem ../features/legacy-containment.md. Nội dung dưới đây chỉ mô tả lịch sử.
- Rule: Buy/sell thị trường và tín hiệu nhận giá trị USDT rồi chia giá để tính coin; limit nhận lượng coin trực tiếp; full dùng USDT khả dụng nhân đòn bẩy và trừ hệ số dự phòng 1%.
- Source: bot.py: place_order, adjust_quantity, get_max_quantity, buy_limit, sell_limit.
- Verification: gap — đọc công thức; chưa kiểm chứng quy tắc thị trường trên sàn.
- Implementation: `bot.py`
- Last reviewed: 2026-12-06
- Exceptions / boundaries: adjust_quantity dùng bước và ngưỡng cố định 0.001, không lấy bộ lọc từng symbol. Nhánh limit không dùng hàm làm tròn này. Full tính lượng trước khi đóng vị thế và không tự đặt đòn bẩy lên sàn.
- Open questions: OQ-002
- Acceptance criteria: Đặc tả hồi quy hiện trạng: với giá cố định, xác nhận market chia USDT cho giá, limit truyền coin trực tiếp, full dùng số dư trước đóng và hệ số 0.99; bước cố định 0.001. Mục tiêu mới theo BR-ATH-002. Chưa có test tự động chạy cho tiêu chí này.
- Test cases: TC-TRADE-002-N, TC-TRADE-002-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-TRADE-002-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).


## BR-TRADE-003 — Bảo vệ được bật riêng cho vị thế đầu tiên
- Status: superseded
- Superseded by: Đường legacy đã bị loại theo yêu cầu Owner ngày 2026-12-06; xem ../features/legacy-containment.md. Nội dung dưới đây chỉ mô tả lịch sử.
- Rule: Mở lệnh không tự gắn TP/SL. start_sl và start_trailing_sl chọn vị thế đầu tiên trong kết quả truy vấn; trước khi đặt hoặc cập nhật stop thì hủy các lệnh của symbol đó.
- Source: bot.py: place_order, start_sl, start_trailing_sl_cmd, trailing_sl_task.
- Verification: gap — chưa kiểm thử nhiều vị thế, dừng tác vụ hay lỗi hủy/đặt stop.
- Implementation: `bot.py`
- Last reviewed: 2026-12-06
- Exceptions / boundaries: SL long = giá vào × (1 − SL%); short = giá vào × (1 + SL%). Trailing bám đỉnh/đáy quan sát kể từ lúc chạy. Tác vụ truy vấn lại vị thế đầu tiên mỗi vòng, có thể chuyển symbol. Không có vị thế có thể gây lỗi next(); không có phục hồi tác vụ qua restart.
- Open questions: OQ-003
- Acceptance criteria: Đặc tả hồi quy hiện trạng: mở market không gọi tạo TP/SL; start_sl chọn vị thế đầu tiên và gọi hủy lệnh symbol; trailing truy vấn lại vị thế đầu tiên. Không coi hành vi này là mong muốn; mục tiêu theo BR-ATH-003. Chưa có test tự động chạy cho tiêu chí này.
- Test cases: TC-TRADE-003-N, TC-TRADE-003-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-TRADE-003-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).


## BR-TRADE-004 — Quyền và danh sách symbol chưa chặn mọi lệnh
- Status: superseded
- Superseded by: Đường legacy đã bị loại theo yêu cầu Owner ngày 2026-12-06; xem ../features/legacy-containment.md. Nội dung dưới đây chỉ mô tả lịch sử.
- Rule: Handler không kiểm tra danh tính user/chat; danh sách symbol chỉ được dùng cho tín hiệu văn bản, không áp dụng cho lệnh giao dịch trực tiếp hoặc đổi chế độ.
- Source: bot.py: main, handle_non_command_messages, buy, sell, use_live; CHAT_ID bị chú thích.
- Verification: gap — chưa kiểm thử quyền hoặc sự kiện channel_post.
- Implementation: `bot.py`
- Last reviewed: 2026-12-06
- Exceptions / boundaries: Phạm vi người có thể gửi update thực tế phụ thuộc cấu hình Telegram bên ngoài, chưa khảo sát. Nhiều symbol có thể gây phản hồi từ chối trước khi tìm thấy symbol khớp; ưu tiên LONG nếu có cả hai từ.
- Open questions: OQ-004
- Acceptance criteria: Đặc tả hồi quy hiện trạng: kiểm tra main và handler không có kiểm quyền user/chat; allowlist symbol chỉ áp dụng tín hiệu văn bản. Mục tiêu bảo vệ theo BR-ATH-004; không thử lệnh trái phép trên tài khoản thật. Chưa có test tự động chạy cho tiêu chí này.
- Test cases: TC-TRADE-004-N, TC-TRADE-004-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-TRADE-004-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).


## BR-TRADE-005 — Môi trường và cấu hình có vòng đời khác nhau
- Status: superseded
- Superseded by: Đường legacy đã bị loại theo yêu cầu Owner ngày 2026-12-06; xem ../features/legacy-containment.md. Nội dung dưới đây chỉ mô tả lịch sử.
- Rule: Bot khởi động ở Testnet; lệnh đổi chế độ thay client chung ngay. Tham số giao dịch chỉ giữ trong bộ nhớ; danh sách symbol được lưu vào settings.json.
- Source: bot.py: USE_TESTNET, SETTINGS, get_binance_client, save_settings, use_testnet, use_live.
- Verification: gap — chưa chạy restart hoặc chuyển môi trường khi có tác vụ nền.
- Implementation: `bot.py` (điểm vào thay thế; settings.json lịch sử đã xóa)
- Last reviewed: 2026-12-06
- Exceptions / boundaries: Đổi chế độ không hủy/đợi tác vụ trailing; tác vụ dùng client toàn cục. Help cố định ghi Testnet. Không có xác nhận Live hoặc lưu chế độ sau restart.
- Open questions: OQ-005
- Acceptance criteria: Đặc tả hồi quy hiện trạng: khởi tạo USE_TESTNET True; đổi môi trường thay client toàn cục; chỉ symbols được ghi settings.json. Mục tiêu cách ly và lưu trạng thái theo BR-ATH-005. Chưa có test tự động chạy cho tiêu chí này.
- Test cases: TC-TRADE-005-N, TC-TRADE-005-F; [tiêu chí và kịch bản](../testing/ACCEPTANCE-CRITERIA.md).
- Failure scenarios: Nhánh TC-TRADE-005-F; [danh mục sự cố](../testing/FAILURE-SCENARIOS.md).

