# Kiểm chứng MAE/MFE qua restart

- Cực trị và mốc thời gian nằm trong JSON trạng thái `positions` của `monitor.sqlite`. Một giao dịch SQLite ghi trạng thái và các quyết định. Đổi tiến trình giữ dữ liệu nếu dùng cùng file và đúng binding tài khoản.
- Railway cần volume ở đúng đường dẫn state của dịch vụ. Với bot chỉ đọc, đặt `ATH_MONITOR_STATE` bên dưới đường mount, ví dụ `/data/monitor`. Với bot Demo Trading, truyền `--demo-state /data/demo`. Đây là hai cấu hình khác nhau. Giữ đường dẫn và volume qua các lần redeploy.
- Kiểm tra trong Railway service xem volume có gắn vào đúng service và mount bao trùm thư mục state. Trước và sau redeploy, so ID vòng đời/đoạn và cực trị của cùng vị thế. Chỉ so khi dữ liệu đã đối soát. Không xoá hoặc tạo lại SQLite để thử.
- ATH lưu mẫu hiện tại và cực trị, không có nhật ký đầy đủ mọi mẫu PnL. Không thể khẳng định ATH từng thấy +3.3 USDT nếu thiếu SQLite của đúng deployment hoặc log quan sát phù hợp. Nếu đỉnh nằm giữa hai lần poll hay lúc đối soát thất bại, nó có thể bị bỏ lỡ. CLI Railway tại workspace chưa liên kết dự án và không làm mới được phiên OAuth nên chưa kiểm tra volume hoặc lịch sử của deployment.

Kiểm thử `python -m unittest discover -s tests` đạt 89 test. Regression đi qua các mẫu 1 → 3.3 → 2 → 1.46, Adopt/Release, mất dữ liệu, mở lại Store rồi sync mẫu 1.34. MAE 1, MFE 3.3 và Giveback 59.39% khi cảnh báo vẫn NOT_ARMED.
