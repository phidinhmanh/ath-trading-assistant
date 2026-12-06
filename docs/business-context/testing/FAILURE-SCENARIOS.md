# Failure Scenarios ATH

- Status: proposed
- Execution status: NOT RUN cho mọi FS và TC.

Mỗi lần mô phỏng cần ghi fixture, sự kiện được chèn, call log giả, trạng thái bền vững và kết quả đối soát. Tham số retry/stale/lease/limit chưa chốt dùng biến fixture rõ ràng, không trở thành mặc định giao dịch.

## FS-01 — Sai quyền hoặc chat
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không gọi API giao dịch/đọc tài khoản qua handler trái quyền; characterization mã cũ chỉ dùng client giả.
- Test cases: TC-ATH-004-F, TC-TRADE-004-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-02 — Đơn vị/filter/leverage không hợp lệ
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Từ chối hành động mục tiêu trước gửi, ghi lý do; kiểm thử fixture min/max và bước từng symbol.
- Test cases: TC-ATH-002-F, TC-TRADE-002-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-03 — Timeout, trạng thái đóng không rõ và fill đến muộn
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không mở phụ thuộc hoặc retry mù; đối soát order/trade/position; không đánh dấu đóng khi chỉ nhận ACK.
- Test cases: TC-ATH-001-F, TC-ATH-007-F, TC-TRADE-001-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-04 — Đổi môi trường hoặc restart giữa thao tác
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không chuyển tài khoản của worker; khôi phục từ dữ liệu bền vững và sàn trước tiếp tục.
- Test cases: TC-ATH-005-F, TC-TRADE-005-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-05 — Trader đóng/mở lại hoặc override
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không dùng trạng thái vòng đời cũ; dừng ghi đè quyền trader và xử lý partial reduction theo lượng thực.
- Test cases: TC-ATH-001-F, TC-ATH-003-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-06 — TP/trailing/Profit Guard cùng phát tín hiệu
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Một đường thực thi; xử lý theo chính sách resolver chờ duyệt, quantity không cộng mù; TP/SL sàn vẫn phải đối soát.
- Test cases: TC-ATH-007-N, TC-ATH-007-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-07 — SL bị hủy/đặt lỗi hoặc danh sách vị thế rỗng
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không báo được bảo vệ; cảnh báo, giữ SL đã có; retry/tái lập chỉ theo quyền và chính sách được duyệt.
- Test cases: TC-ATH-003-F, TC-ATH-008-F, TC-TRADE-003-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-08 — Database lỗi trước và sau gửi
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Trước gửi chưa lưu được intent: không gửi thường. Sau gửi chưa ghi được ACK: coi unknown và đối soát, không rollback giả.
- Test cases: TC-ATH-005-F, TC-ATH-007-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-09 — Hai instance, lease hết hạn và worker cũ sống lại
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Một executor được phép; kiểm tra fencing và xử lý request đang bay, không chỉ khóa bộ nhớ.
- Test cases: TC-ATH-005-F, TC-ATH-007-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-10 — Khóa chưa xác minh hoặc cài đặt thất bại
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: OQ-006 còn pending; không đưa khóa vào log/tài liệu và không thử Live.
- Test cases: TC-ATH-006-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-11 — Giá stale, lệch nguồn hoặc mất mạng
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Dừng quản lý động dựa giá cũ, giữ bảo vệ sàn; không coi lỗi fetch là quantity 0; đối soát trước tiếp tục.
- Test cases: TC-ATH-005-F, TC-ATH-008-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-12 — Preset thiếu, đổi khi có intent đang chờ
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không tự chọn preset; kiểm version, xác nhận đổi và đánh giá rủi ro; vô hiệu intent cũ không còn hợp lệ.
- Test cases: TC-ATH-003-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-13 — Entry Limit partial fill rồi cancel/reconnect
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Quantity đã khớp thuộc position; remainder thuộc pending, cancel ACK không loại bỏ fill đến muộn; không hủy lệnh trader ngoài quyền.
- Test cases: TC-ATH-007-F, TC-ATH-003-N; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.

## FS-14 — Kill Switch, daily loss, đổi margin/leverage
- Trigger: chèn tình huống nêu trong tiêu đề trước/sau bước gửi và sau restart khi phù hợp.
- Expected: Không tự emergency close hoặc tự thay account mode; áp dụng phạm vi/cấp đã duyệt và giữ bảo vệ sàn.
- Test cases: TC-ATH-008-F; [chi tiết Given/When/Then](ACCEPTANCE-CRITERIA.md).
- Status: NOT RUN; không có kết quả pass.
