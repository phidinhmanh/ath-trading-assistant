# Luồng giao dịch và vận hành

## Mục đích, tác nhân và điểm vào

Người gửi lệnh Telegram điều khiển tài khoản Binance gắn với client toàn cục. Tiến trình đọc thông tin xác thực từ môi trường, symbol từ settings.json, đăng ký handler trong main rồi chạy polling. Chưa có vai trò quản trị/người xem tách biệt trong mã.

## Luồng bình thường

1. Người dùng gửi `/buy BTCUSDT 100`, `/sell BTCUSDT 100` hoặc tín hiệu chứa symbol được cấu hình và LONG/SHORT.
2. place_order cố đóng toàn bộ vị thế, thử đặt đòn bẩy, đọc giá gần nhất.
3. Đổi giá trị USDT thành lượng coin, làm tròn bước cố định; trả lỗi nếu bằng 0.
4. Gửi market buy/sell và phản hồi kết quả. Lệnh stop không tự tạo.
5. Người vận hành gọi start_sl hoặc start_trailing_sl riêng nếu muốn kích hoạt chức năng đó. Bot chọn vị thế đầu tiên; hủy các lệnh symbol trước khi tạo stop.

Các quy tắc: [BR-TRADE-001 đến BR-TRADE-005](../rules/trading.md).

## Nhánh khác và thất bại

- Limit nhận lượng coin và giá, cố đóng vị thế rồi gửi lệnh chờ. Không có máy trạng thái nội bộ theo dõi chờ → khớp → hủy; các trạng thái nằm trên sàn.
- Full tính lượng từ số dư trước khi đóng vị thế, rồi gửi market. Không đồng nhất với cách tính USDT của lệnh buy/sell.
- close_all_positions_core trả False khi có lỗi nhưng nhiều bên gọi bỏ qua kết quả; set_leverage ghi log lỗi rồi cho luồng tiếp tục. Không có rollback.
- Lỗi lấy số dư trả 0; lỗi lấy vị thế trả danh sách rỗng. Giao diện có thể không phân biệt lỗi dịch vụ với tài khoản trống.
- Hủy lệnh không đồng nghĩa đóng vị thế. Thông báo “đã đóng” ở một số handler xuất hiện trước xác nhận hoặc bỏ qua lỗi.
- Báo cáo đóng vị thế được tạo trước khi đặt lệnh đóng; thời điểm “Closed” và giá “Exit Price” là dữ liệu chụp, không phải xác nhận giao dịch đã khớp.
- Trailing tồn tại trong bộ nhớ tiến trình; thiếu vị thế hoặc lỗi truy vấn có thể làm tác vụ dừng. Đổi client toàn cục có thể tác động tác vụ đang chạy.

## Kịch bản giải thích bằng số

Giả sử `/buy BTCUSDT 100`, giá truy vấn 50.000 USDT/BTC: lượng thô = 100 / 50.000 = 0,002 BTC, trước sai số số thực và bước làm tròn. Bot đã cố đóng cả vị thế ETH nếu có trước khi gửi lệnh BTC. Với `/buy_limit BTCUSDT 0.002 50000`, số 0.002 được truyền trực tiếp làm lượng coin. Đây là ví dụ minh họa công thức, không phải kết quả giao dịch đã thử.

## Truy vết và khoảng trống

Nguồn: bot.py — main, place_order, close_all_positions_core, get_balance, get_positions, start_sl, trailing_sl_task và các command handler. Chưa có bộ test tự động. check.py có thao tác đặt market order nên không được chạy như test. Các yêu cầu chưa rõ được giữ ở [OQ-001 đến OQ-006](../OPEN-QUESTIONS.md).
