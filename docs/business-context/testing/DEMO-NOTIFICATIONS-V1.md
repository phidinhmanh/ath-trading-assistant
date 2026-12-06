# Policy thông báo Demo V1

Status: approved-for-demo-testing. Approved by: user, in-session, 2026-12-06.

Phạm vi: Owner bật gửi thông báo trên Futures Demo; không mở quyền giao dịch. Policy `config/monitor-demo.json` được đóng gói trong Docker và chỉ được nạp cho môi trường Demo. Không chuyển policy này sang Live. Tham số chỉ phục vụ thử nghiệm Demo, chưa được hiệu chỉnh từ dữ liệu thị trường dài hạn.

## Cấu hình

- Thiếu SL: CRITICAL; SL bảo vệ một phần: WARNING. Không đọc được SL là UNKNOWN, tạo Monitoring WARNING, không kết luận thiếu SL.
- Loss: PnL / InitialRisk ≤ -0.5; thiếu InitialRisk thì chưa có tín hiệu Loss.
- Stop: khoảng cách có dấu tới SL ≤ 1 ATR Wilder 14, nến mark-price một phút đã đóng. Không dùng khoảng cách này làm xác suất chạm SL.
- Profit: MFE đoạn hiện tại đạt ít nhất 10 USDT, Giveback ≥ 40%.
- Market: EWMA nhanh/chậm ≥ 1.5 và lợi suất log đi bất lợi ≥ 0.01 trên cả cửa sổ 2 và 5 nến; Fast Path CRITICAL khi lợi suất log bất lợi ≥ 0.03 trên cửa sổ 2 nến. Đây là tham số thử nghiệm bổ sung cho bộ ngưỡng được Owner đồng ý; không phải bảo đảm phát hiện mọi cú giảm. EWMA tăng khi giá đi thuận vị thế không đủ để cảnh báo.
- Recovery factor 0.8, group delay 10 giây. Không đặt giờ ngủ trong preset.
- Repeat WATCH/WARNING/CRITICAL: 900/300/60 giây. Cooldown: 300/60/0 giây. Tối đa số lần thử gửi mỗi event: 3/3/5; lỗi Telegram vĩnh viễn vẫn dừng theo phân loại lỗi. ACK không xóa rủi ro; CRITICAL vẫn nhắc lại.
- Demo không có uniMMR/accountStatus Portfolio Margin; account_status để rỗng, không tạo cảnh báo PM giả. Monitoring Risk vẫn hoạt động.

## Kiểm chứng 2026-12-06

Command: `python -m unittest discover -s tests -q` — 55 tests PASS, gồm 8 ca mới trong `tests/test_demo_notifications.py`:

1. Nạp preset đầy đủ; từ chối dùng preset Demo cho Live.
2. Coverage NONE tạo CRITICAL/FAST và Outbox có thể claim ngay; PARTIAL tạo WARNING và đợi group delay sau cooldown.
3. Monitor thật + SQLite: InitialRisk 20, PnL -10 tạo Loss WARNING và queue.
4. MFE 15 → PnL 9 tạo Giveback WARNING; PnL cực nhỏ không kích hoạt Giveback.
5. Nến đóng tổng hợp: LONG/SHORT đi thuận không tạo Market CRITICAL; đi ngược mạnh tạo CRITICAL; khoảng cách SL 0.5 ATR tạo Stop WARNING.
6. ACK, restart và giờ ngủ không chặn repeat CRITICAL sau 60 giây.
7. Replay deterministic với fixture tổng hợp trong test: Critical Recall=1, False Recovery Rate=0, không còn Outbox chưa gửi. Transport mô phỏng 25 ms, không phải độ trễ Telegram đo thực tế.
8. Mất nguồn positions tạo Monitoring WARNING và queue.

Giới hạn: đây là kiểm chứng logic với dữ liệu tổng hợp và giao nhận mô phỏng, chưa có mẫu đại diện để kết luận tỷ lệ báo giả, độ trễ thị trường thực hoặc Night Interruptions thực tế. Không giả lập số liệu này thành bằng chứng vận hành. Chưa kiểm chứng end-to-end gửi Telegram bằng preset, chưa build Docker vì daemon local chưa chạy. Watchdog vẫn phải chạy riêng để phát hiện tiến trình bot chết; preset không thay thế watchdog. Không cam kết đánh thức Owner.

## Bật trên Railway

Sau deploy image mới, đặt `ATH_ENVIRONMENT=demo`, `ATH_MONITORING=true`, `ATH_MONITOR_CONFIG=/app/config/monitor-demo.json`. Giữ thư mục SQLite trong volume. Chạy `/sync`, `/status`; phải thấy Alert đã bật theo policy. Adopt/risk theo từng vòng đời để có Loss/R. Cảnh báo có điều kiện, không nhắn mọi poll; các cảnh báo tồn tại từ shadow có thể chờ đến repeat interval mới được gửi. Chỉ chạy một poller cho token Demo.

Tắt gửi: xóa ATH_MONITOR_CONFIG rồi restart để quay về shadow; dữ liệu giám sát tiếp tục được giữ.
