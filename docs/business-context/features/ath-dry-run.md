# ATH V0.1 Dry Run

Chạy từ thư mục dự án với Python 3.10 trở lên. ATH V0.1 sử dụng thư viện chuẩn và tiếp nhận JSON Lines qua stdin. ID, giá, bộ lọc và giới hạn trong ath/dry-run.example.json là dữ liệu mô phỏng.

~~~powershell
@(
  '{"update_id":1,"message":{"from":{"id":123},"chat":{"id":123,"type":"private"},"text":"/market BTCUSDT BUY 100"}}'
  '{"message":{"from":{"id":123},"chat":{"id":123,"type":"private"},"text":"/status 1"}}'
) | python -B -m ath --config ath/dry-run.example.json --state-dir (Join-Path $env:TEMP ath-example)
~~~

Dòng đầu lưu ý định và gửi tới sàn giả. Dòng thứ hai truy vấn kết quả theo update ID. Chạy lại với cùng thư mục và nội dung để đọc lại cùng client order ID. Dùng /status để xem trạng thái sẵn sàng. ACCEPTED là biên nhận của sàn giả. V0.1 chưa mô phỏng khớp lệnh.

Mỗi tài khoản tạo ledger.sqlite và exchange.sqlite trong thư mục trạng thái. Tệp ledger giữ ý định và audit. Tệp exchange giữ biên nhận và số lần gửi giả lập để kiểm tra sự cố qua restart. Khóa SQLite độc quyền nằm trong thư mục tạm dùng chung của tiến trình trên máy. Các executor cùng phạm vi phải dùng cùng thư mục tạm. Chạy nhiều máy cần thiết kế quyền thực thi riêng.

~~~powershell
python -B -m unittest discover -s tests -v
~~~

Bộ kiểm thử bao phủ quyền Owner, bộ lọc, giới hạn thiếu hoặc bị vượt, phát lại và xung đột, SQLite lỗi trước gửi, khóa executor và timeout sau khi nhận lệnh. Ca timeout mô phỏng tra cứu chưa có kết quả ngay. Sau restart, ATH tìm biên nhận cũ và tổng số lần gửi vẫn là một.

P01–P18 và giới hạn vận hành vẫn chờ xác nhận. Xem [kiến trúc V1](../architecture/SYSTEM-OVERVIEW.md) và [hợp đồng ATH](../rules/ath-contract.md).
