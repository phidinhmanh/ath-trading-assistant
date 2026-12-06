# Luồng quản lý ATH đề xuất

- Status: proposed
- Nguồn: đề xuất người dùng cung cấp ngày 2026-12-05; chưa phê duyệt, chưa triển khai.

## Entry thủ công và Auto Adopt

Trader chọn Entry, hướng và lượng trên Binance hoặc Telegram theo chính sách còn chờ duyệt. Bot phát hiện vị thế, xác định environment/account/symbol/side và mã vòng đời. Chỉ tiếp quản khi có phạm vi cho phép và preset hợp lệ; nếu chưa đủ cấu hình thì báo cần quyết định, không tự đoán chiến lược hoặc tham số.

Không tự tìm Entry, không tự ADD. OPEN/ADD/REDUCE/CLOSE/REVERSE phải là ý định riêng, kiểm quyền và rủi ro trước thực thi. REVERSE One-way cần xác nhận. Lỗi đóng hoặc trạng thái chưa rõ chặn mở phụ thuộc.

## Vòng đời quản lý khái niệm

Phát hiện → chờ quyền/preset → đang quản lý → đối soát đóng → kết thúc. Trader có thể chuyển sang quản lý thủ công; lỗi dữ liệu dẫn đến trạng thái chưa xác định/cần đối soát, không phải đã đóng. Đây là mô hình nghiệp vụ đề xuất, chưa phải enum hay schema triển khai.

Mỗi vòng đời giữ preset, lượng còn lại, entry, mức TP đã khớp, trạng thái SL, Peak PnL và thông tin đối soát riêng. Đóng rồi mở lại cùng symbol phải tạo vòng đời mới, không kế thừa trailing hoặc TP cũ. Sự kiện đến trễ của vòng đời cũ không được sửa vị thế mới.

## Thêm/giảm vị thế và thoát từng phần

Khi trader thêm lượng, đồng bộ entry trung bình và lượng; tính lại TP/SL và kiểm tra rủi ro nhưng không tự nới SL tăng mức lỗ. Khi giảm một phần hoặc TP khớp, chỉ quản lý phần lượng còn lại, làm tròn theo filters và tránh lệnh đóng vượt vị thế. Quy tắc chia phần dư và tỷ lệ TP còn chờ OQ-015.

SL ban đầu, Multi TP, Breakeven, Trailing, Profit Guard và thoát theo thời gian là các khả năng theo preset, chưa có tham số mặc định được duyệt. Cần điều phối các chức năng để không ghi đè bảo vệ hoặc vô tình đảo chiều khi TP/SL khớp gần nhau. Cách dùng lệnh chỉ giảm vị thế phải phù hợp chế độ tài khoản đã xác nhận.

## Manual Override và quyền sở hữu lệnh

Theo dõi lệnh do bot tạo và lệnh trader tạo; chỉ sửa/hủy trong quyền được cấp. Trader tiếp quản thì bot dừng ghi đè các lệnh liên quan. Không hủy SL đang bảo vệ chỉ vì dừng tác vụ. SL bị trader hủy phải cảnh báo; có tái lập hay không phụ thuộc chính sách quyền quản lý, không tự tranh quyền với trader.

## Emergency Close

Đóng khẩn cấp toàn tài khoản là thao tác riêng cần xác nhận phạm vi. Không tự chọn emergency close khi đặt SL lỗi hoặc vượt lỗ ngày nếu chính sách chưa duyệt. Retry phải hữu hạn nhưng số lần/khoảng thời gian đang chờ OQ-022. Chỉ dọn lệnh thuộc quyền và báo kết quả đã đối soát, kể cả trường hợp thành công một phần.

## Timeout, mất kết nối và Recovery

Timeout sau gửi lệnh là kết quả chưa xác định: dùng định danh ý định/lệnh để truy vấn trước khi retry, không gửi lại mù. Mất kết nối giữ SL trên sàn, cảnh báo bot không cập nhật quản lý động. Sau restart/reconnect: nạp trạng thái → lấy vị thế/lệnh/khớp thực tế → đối soát và xử lý sai lệch → xác nhận quyền/preset → tiếp tục. Không tự đóng vị thế vì restart.

Đổi môi trường giao diện không đổi client của tác vụ đang chạy. Live/Testnet có kho trạng thái riêng. Audit log ghi môi trường, vòng đời, người/nguồn yêu cầu, hành động, kết quả và trạng thái đối soát; không lưu secrets.

## Kịch bản nghiệm thu cần có

1. Long ETH và BTC đồng thời: quản lý BTC không đóng ETH, TP/SL thuộc trader vẫn được giữ.
2. BTC 0,01 tăng thêm 0,02: đồng bộ quantity 0,03 và entry từ sàn; không kế thừa lượng bảo vệ sai hoặc tăng mức lỗ ngầm.
3. Đóng một phần thủ công: lượng TP/SL còn lại không vượt vị thế; lệnh ngoài quyền không bị hủy.
4. Đóng rồi mở BTC lại: mã vòng đời mới, Peak PnL và TP progress mới.
5. Gửi stop rồi timeout: phát hiện stop đã có, không tạo bản sao; nếu chưa xác định thì cảnh báo và đối soát.
6. Mất mạng/restart: SL còn trên sàn; trước đồng bộ không gửi lệnh mới dựa trên dữ liệu cũ.
7. Trader sửa SL cùng lúc với bot: ưu tiên quyền quản lý đã chốt, không lặp ghi đè.
8. TP/SL kích hoạt gần nhau: xác nhận khớp và lượng còn lại, không phát sinh vị thế ngược.

Các kịch bản chưa được chạy; xem [tiêu chí theo quy tắc](../rules/ath-contract.md) và [câu hỏi mở](../OPEN-QUESTIONS.md).
