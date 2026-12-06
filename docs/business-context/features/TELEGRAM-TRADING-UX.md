# Telegram Trading UX và Trade Plan Demo

Phạm vi do user xác nhận trong phiên ngày 2026-12-06. Giao dịch chỉ chạy trên Futures Demo. Portfolio Margin Live tiếp tục chỉ đọc.

## Vị thế và thông báo

`/positions` của Demo Trading hiển thị số vị thế, tổng PnL và trạng thái dữ liệu. Mỗi vòng đời hiện một lần trong danh sách, CRITICAL ở đầu. Entry, Mark và các mức TP/SL hiển thị khi có dữ liệu. Peak và Giveback dùng kết quả đã lưu của Monitor. Danh sách dùng một tin nhắn, tối đa năm vị thế mỗi trang. Chi tiết, nút quay lại, đổi trang và Refresh cập nhật chính tin nhắn đó. Refresh dùng dữ liệu mới nhất mà bot đã có. Việc mở hoặc đọc view không thay đổi đoạn đo hay cực trị.

Nút Adopt/Release yêu cầu đúng người dùng, chat riêng và vòng đời hiện tại. Nút Market, Limit và Edit TP/SL đưa cú pháp để Owner nhập mức giá và lượng. Bot không hiển thị Cancel hoặc Close. Cảnh báo gửi nội dung ngắn và dẫn về `/positions`, `/status` hoặc `/order`. Lý do kỹ thuật và trạng thái cảnh báo vẫn nằm trong audit.

Thông báo Telegram ghi mức cảnh báo bằng tiếng Việt, vị thế liên quan, tình trạng và chỗ kiểm tra tiếp. Phục hồi bảo vệ ghi rõ ATH đã thấy SL bao phủ toàn bộ. Giveback có nội dung riêng và hiển thị tỷ lệ lợi nhuận giảm từ đỉnh nếu có số liệu. Có SL không làm mất tín hiệu Giveback. Tin phục hồi không yêu cầu xác nhận đã xem. Audit giữ nguyên mã kỹ thuật, severity và dữ liệu gốc. Tin đã nằm trong Outbox giữ nguyên nội dung lúc lập để không sửa kết quả gửi đang chờ đối soát.

Preview ghi rõ lệnh chưa được gửi. Ví dụ `/sl ETHUSDT BUY 1377` mới ở PENDING_CONFIRMATION sẽ không thay đổi Coverage và không dừng cảnh báo thiếu SL. Owner cần xác nhận trong 60 giây. Sau đó chỉ tính là có bảo vệ khi Monitor đọc được SL đang hoạt động.

Phản hồi lệnh, màn hình inline và cảnh báo dùng định dạng mã nội tuyến của Telegram cho giá, lượng, số dư, PnL, tỷ lệ, thời gian và mã lệnh. Số đo được làm tròn tới tối đa hai chữ số sau dấu thập phân tại lớp hiển thị. Giá và lượng dùng để kiểm tra, gửi lệnh hoặc lưu audit giữ nguyên độ chính xác. Thời gian, mã lệnh, ID đoạn đo và ví dụ lệnh có thể copy giữ nguyên.

Tin PnL mới trong chat riêng dùng hiệu ứng tin nhắn gốc của Telegram. Tổng PnL dương dùng pháo giấy, tổng âm dùng hiệu ứng không thích, còn tổng bằng 0 hoặc chưa xác minh thì hiển thị bình thường. Hiệu ứng áp dụng cho cả tin khi gửi mới. Refresh và phân trang chỉ sửa tin hiện có. Bot gửi lại nội dung bình thường nếu Telegram từ chối ID hiệu ứng. [Tham số message_effect_id](https://core.telegram.org/bots/api#sendmessage).

Với bot đủ điều kiện gửi Custom Emoji, chữ số PnL dương dùng bộ số xanh và PnL âm dùng bộ số đỏ từ [AttractivePack](https://t.me/addemoji/AttractivePack). Các số khi nhập lệnh và các chỉ số khác giữ font mono. Telegram có thể từ chối Custom Emoji nếu bot chưa đủ điều kiện. Khi đó ATH giữ toàn bộ số PnL dạng mono. [Điều kiện của Telegram](https://core.telegram.org/bots/api#formatting-options).

## Trade Plan

```text
/market BTCUSDT LONG 100 TP=47633 SL=38972.4
/limit BTCUSDT LONG 100 43000 TP=47633 SL=38972.4
```

Owner xác nhận một lần bằng `/confirm ID`. Các mức trong ví dụ cần thỏa bộ lọc và đúng phía giá tham chiếu tại thời điểm thao tác. Bot lưu giá SL và TP cùng intent Entry trong SQLite. Trước khi đặt bảo vệ, bot kiểm tra Entry ở trạng thái cuối, trade history khớp ID của Entry, vòng đời, chiều, chế độ One-way, lượng thực tế và lệnh còn treo. Nếu thấy giao dịch khác làm mất căn cứ đối soát, bot dừng kế hoạch và báo Owner. Nếu dữ liệu chậm, bot tiếp tục chờ dữ liệu thay vì suy từ số lượng đơn lẻ.

Limit khớp một phần còn treo: bot báo CRITICAL, không tự hủy Entry, không đặt lệnh close-all khi Entry còn có thể khớp thêm. Owner xử lý phần treo qua Binance Demo UI hoặc để nó khớp hết. Khi sàn xác minh Entry đã kết thúc, có khối lượng khớp và không còn Entry mở, bot có thể bảo vệ lượng vị thế thực tế đã đối soát. Limit hủy mà chưa khớp không tạo SL/TP.

Mỗi bước bảo vệ diễn ra trong các vòng đối soát tiếp theo và còn phụ thuộc ngân sách lệnh. SL được gửi trước. Bot chỉ gửi TP khi xác minh được đúng SL trong danh sách Algo còn mở. Kế hoạch chỉ báo VERIFIED khi đã xác minh cả hai. Nếu SL bị từ chối, bot gửi CRITICAL và dừng trước bước TP. Nếu kết quả gửi chưa xác định, bot đọc lại bằng client ID đã lưu, không gửi lại ID mới. SQLite lưu intent con và liên kết với kế hoạch trong cùng transaction trước lần gửi. Khi tiến trình khởi động lại, vòng poll có thể tiếp tục phần kế hoạch đã được xác nhận trước đó.

## Quản lý mức bảo vệ đang có

`/tp SYMBOL LONG PRICE`, `/sl SYMBOL LONG PRICE` và `/edit SYMBOL LONG SL=PRICE` đều có thể tạo preview một lệnh bảo vệ còn thiếu. `/edit SYMBOL LONG TP=PRICE SL=PRICE` đối chiếu mức cũ và mới, có ước tính lỗ tại SL từ Entry và lượng vị thế khi có dữ liệu. Mức ước tính chưa tính phí, trượt giá hay thực thi ở thời điểm gap.

Thay lệnh đã mở vẫn thực hiện qua Binance Demo UI trong bản này. Hướng thiết kế cho đợt sau: khóa vòng đời, chụp ID/cấu hình lệnh cũ và giá mới trước confirm, kiểm tra lại trước khi thay. Chỉ cân nhắc đặt lệnh mới trước và hủy lệnh cũ sau khi quan sát được lệnh mới còn hiệu lực nếu Demo đã chứng minh có thể giữ hai lệnh bảo vệ tương đương trong khoảng chuyển tiếp. Nếu đặt mới thất bại, giữ lệnh cũ. Nếu đặt hoặc hủy có kết quả chưa xác định, tra cứu bằng ID và dừng bước tiếp theo cho tới khi trạng thái rõ. Cần ca Demo kiểm tra xung đột hai trigger, vị thế đóng/mở lại trong lúc thay, và timeout cả hai nhánh. [API USDⓈ-M Trade](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade).

## Kiểm chứng

Regression mô phỏng sàn bao gồm Market qua SL rồi TP, mất phản hồi SL và restart không gửi thêm, Limit khớp một phần rồi hủy phần còn treo, từ chối SL và không gửi TP, cùng trường hợp fill từ order khác. Dispatcher kiểm tra callback người ngoài và ID vòng đời không còn hợp lệ. Chưa xác minh các lệnh ghi của Trade Plan trên Binance Demo thật.

