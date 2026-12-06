# Business Policy V1.0 — bản chờ xác nhận

- Status: proposed
- Nguồn: lựa chọn và mặc định đề xuất trong nội dung người dùng cung cấp ngày 2026-12-05.
- Approved policies: chưa có trong phiên; không coi việc yêu cầu cập nhật tài liệu là chọn mặc định.

P01–P10 tương ứng P1–P10 cũ. Danh sách này không trả lời thay các OQ chi tiết. Phê duyệt một lựa chọn cũng chưa xác định các tham số thiếu. Nếu lựa chọn mới mâu thuẫn hợp đồng đề xuất, cập nhật hợp đồng và giữ lịch sử thay vì coi cả hai cùng đúng.

## P01 — Nguồn Entry
- Options: Binance và Telegram / chỉ Binance / chỉ Telegram.
- Proposed default: Binance và Telegram.
- Lý do: Linh hoạt khi giao dịch.
- Related questions: OQ-004, OQ-007, OQ-008.
- Decision: pending.

## P02 — Số vị thế
- Options: Nhiều độc lập / một vị thế toàn tài khoản.
- Proposed default: Nhiều độc lập.
- Lý do: Tránh ảnh hưởng vị thế khác.
- Related questions: OQ-001, OQ-011.
- Decision: pending.

## P03 — Tiếp quản vị thế mới
- Options: Auto theo preset đã bật / xác nhận Telegram / thủ công.
- Proposed default: Auto theo preset đã bật.
- Lý do: Giảm nhu cầu canh lệnh.
- Related questions: OQ-003, OQ-009, OQ-039.
- Decision: pending.

## P04 — Đơn vị mặc định
- Options: USDT Notional / USDT Margin / Coin Quantity.
- Proposed default: USDT Notional.
- Lý do: Giữ ý nghĩa của lệnh market hiện tại.
- Related questions: OQ-002.
- Decision: pending.

## P05 — Position Mode
- Options: One-way trước / cả One-way và Hedge.
- Proposed default: One-way trước.
- Lý do: Giảm độ phức tạp của V1.
- Related questions: OQ-012.
- Decision: pending.

## P06 — SL đầu
- Options: Preset / trader đặt trước / xác nhận từng vị thế.
- Proposed default: Preset.
- Lý do: Tự động bảo vệ vị thế.
- Related questions: OQ-003, OQ-014.
- Decision: pending.

## P07 — Không đặt được SL
- Options: Retry, cảnh báo, chờ / emergency close theo điều kiện đã duyệt.
- Proposed default: Retry, cảnh báo, chờ.
- Lý do: Tránh tự đóng ngoài ý muốn.
- Related questions: OQ-022.
- Decision: pending.

## P08 — TP/SL của trader
- Options: Giữ và đồng bộ / tiếp quản khi cấp quyền / dừng quản lý động.
- Proposed default: Giữ và đồng bộ.
- Lý do: Tôn trọng quyền của trader.
- Related questions: OQ-013, OQ-025, OQ-031.
- Decision: pending.

## P09 — Trader tăng vị thế
- Options: Tính lại và kiểm rủi ro / dừng và yêu cầu xác nhận.
- Proposed default: Tính lại và kiểm rủi ro.
- Lý do: Duy trì quản lý vị thế sau khi tăng lượng.
- Related questions: OQ-010, OQ-017, OQ-021, OQ-037.
- Decision: pending.

## P10 — Phạm vi sàn
- Options: Binance Futures trước / nhiều sàn ngay.
- Proposed default: Binance Futures trong V1.
- Lý do: Tập trung hoàn thiện sản phẩm.
- Related questions: PRODUCT-VISION.md.
- Decision: pending.

## P11 — Tự tìm Entry
- Options: Không / có.
- Proposed default: Không.
- Lý do: Giữ quyền quyết định Entry cho trader.
- Related questions: OQ-007.
- Decision: pending.

## P12 — Tự tăng lượng
- Options: Không / có theo chiến lược.
- Proposed default: Không.
- Lý do: Giữ quyền kiểm soát vốn cho trader.
- Related questions: OQ-010.
- Decision: pending.

## P13 — Vị thế trước startup
- Options: Tiếp quản trong phạm vi / xác nhận / không tiếp quản.
- Proposed default: Tiếp quản trong phạm vi.
- Lý do: Khôi phục quản lý sau restart.
- Related questions: OQ-009, OQ-030.
- Decision: pending.

## P14 — Quyền Telegram
- Options: Owner Private Chat / thêm Operator / thêm Operator và Viewer.
- Proposed default: Owner Private Chat.
- Lý do: Phù hợp sử dụng cá nhân.
- Related questions: OQ-004.
- Decision: pending.

## P15 — Live/Testnet
- Options: Tách hoàn toàn / cùng runtime nhưng có cơ chế cô lập.
- Proposed default: Tách hoàn toàn.
- Lý do: Giảm rủi ro vận hành.
- Related questions: OQ-005, OQ-035.
- Decision: pending.

## P16 — Đổi preset đang chạy
- Options: Xác nhận / tự áp dụng nếu không tăng rủi ro / chỉ vị thế mới.
- Proposed default: Xác nhận.
- Lý do: Tránh thay đổi ngoài ý muốn.
- Related questions: OQ-033.
- Decision: pending.

## P17 — Entry Limit chờ
- Options: Pending Order Manager riêng / chỉ quản lý sau khớp.
- Proposed default: Chỉ quản lý sau khi khớp trong V1.
- Lý do: Giảm phạm vi phát triển V1.
- Related questions: OQ-029, OQ-040.
- Decision: pending.

## P18 — Vượt lỗ ngày
- Options: Cảnh báo và khóa Entry qua bot / đóng theo chính sách đã duyệt.
- Proposed default: Cảnh báo và khóa Entry qua bot.
- Lý do: Tránh tự ý đóng vị thế.
- Related questions: OQ-024, OQ-036.
- Decision: pending.

## Xác nhận riêng về API Key

OQ-006: chưa xác minh / chưa thu hồi / đã thu hồi / chưa từng dùng khóa thật. Hiện trạng tài liệu: chưa xác minh, chưa có bằng chứng mới. “Đã thu hồi” phải có xác nhận từ chủ khóa (ngày, phạm vi, bằng chứng đã che nhạy cảm); không gửi giá trị khóa. OQ-006 còn yêu cầu bằng chứng cài sạch/test, không tự answered toàn bộ chỉ từ thu hồi khóa.

## Tham số và chính sách còn thiếu

Giá trị leverage/margin/notional/exposure; mức lỗ ngày và timezone tính ngày; lượng TP/SL, BE, Peak PnL; nguồn Mark/Last; ưu tiên exit; retry/timeouts/stale/lease; xử lý partial fill/phần dư; quyền khẩn cấp khi DB lỗi; định nghĩa Pause/Freeze/Emergency; đổi margin mode và preset chưa được duyệt. Không đặt giá trị giả định vào cấu hình thực thi.

## Cách trả lời

Có thể gửi “P01: …; P02: …; OQ-027: …; OQ-006: chưa xác minh”. Chỉ chuyển rule thành confirmed khi nội dung đầy đủ được duyệt, ghi Approved by, ngày và nguồn. Giữ các OQ chưa đủ câu trả lời ở open. Không đòi trả lời hết 40 mục để làm phần tài liệu hoặc nền tảng độc lập.
