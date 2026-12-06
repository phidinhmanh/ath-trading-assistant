# Bằng chứng Advanced Position Intelligence P0

Ngày kiểm tra: 2026-12-06. Quy tắc: [BR-INTEL-001](../strategies/ADVANCED-POSITION-INTELLIGENCE.md).

## Kết quả

- `python -m unittest discover -s tests -q`: 87 tests PASS sau sửa health/format thời gian, gồm regression V0.1/V0.2/V0.3/notification policy và 27 ca Intelligence.
- Golden test so với phép tính trước refactor: ATR Wilder, EWMA và ATR Distance 1m bằng nhau chính xác.
- Replay fixture tổng hợp schema v2, bật/tắt nghiên cứu: baseline records, decisions audit, Outbox, delivery và metrics đều bằng nhau. Bốn research events được ghi riêng; một nhãn adverse-price khớp hai detection, union chỉ match một lần và báo một duplicate. Kết luận INSUFFICIENT_DATA, không diễn giải recall mẫu này thành hiệu quả thị trường.
- Smoke GET Binance Demo thật: bốn vòng Monitor.sync trong SQLite tạm đều source_ok, không có baseline errors. ATR 1m/5m/15m/1h/4h đều VALID, handler /intel render thành công, research errors rỗng. Không khởi chạy polling/delivery, không gọi API ghi và không sửa SQLite đang dùng của bot.
- Docker image chưa build xác minh trong lượt này; preset được COPY tường minh và allowlist trong .dockerignore. Chưa triển khai Railway hoặc kiểm chứng command qua Telegram thật.

## Tái lập

```powershell
python -m unittest discover -s tests -v
python -m ath.live.replay tests/fixtures/intel-replay-v2.json --config config/monitor-demo-research.json --compare
python -m ath.live.replay tests/fixtures/intel-replay-v2.json --config config/monitor-demo-research.json --compare --benchmark
```

[Báo cáo tóm tắt đã lưu](INTELLIGENCE-P0-RESULTS.json) có hash decisions/Outbox hai phía, research events, evaluation và runtime local. Không bật benchmark thì replay deterministic; benchmark có số đo thời gian phụ thuộc máy nên không dùng để so khớp byte. API weight trong fixture là dữ liệu mô phỏng, không phải phép đo lưu lượng Binance thật.

## Các ca và giới hạn

- Thuật toán: tính tay ATR nhiều interval, ER trend/flat, CUSUM đối xứng BUY/SELL và hysteresis, DC theo cực trị, zero scale.
- State: restart tiếp tục giống chạy liên tục, phát lại snapshot không nhân event, đổi lượng giữ vòng đời, close/reopen và đổi version mở state mới.
- Dữ liệu: nến tương lai bị lọc theo cutoff, gap/stale không phát detection giả, gap không bridge được reset tường minh, timeframe hỏng không xóa khung khác.
- Isolation: inject lỗi tính toán và SQLite trước/sau ghi nghiên cứu, baseline vẫn commit; research transaction rollback riêng.
- Transport: baseline fetch trước, tối đa một request bổ sung, không fetch 1m lần hai, cache theo interval, timeout hai giây, cap vòng/phút và reserve bị chặn trước network, 429/418 dùng backoff chung nhưng lỗi research không thêm vào baseline errors của snapshot hiện tại.
- Interface: /intel off, không có vị thế, hai side, BUY/LONG aliases, stale display, Owner guard và giới hạn import không có adapter/executor/alerts.
- Sau review: counter BUDGET_BLOCKED không tăng trên snapshot lặp, giữ qua restart, phục hồi reset; status hiện reserve/budget và số vị thế 1m hợp lệ; WARMING_UP/DEGRADED/NO_POSITIONS/STALE được phân biệt. Thời gian render đúng UTC và UTC+7, không còn nhãn ms thô. Chuỗi DC đơn điệu không phát mỗi nến. Catch-up ba nến liên tục tạo historical=True, được loại khỏi detection online và không phát trùng khi replay snapshot.
- Dataset: chỉ một adverse-price label tổng hợp, chưa đủ 30 labels/ba symbol/hai regime/100 giờ và tập đánh giá thời gian độc lập. Không đủ dữ liệu để chứng minh giá trị bổ sung; không đưa tín hiệu mới vào policy alert.

Các test dùng thời gian và transport giả cho trường hợp biên; smoke thật chỉ xác minh đường đọc/chuẩn hóa/render. Không chứng minh độ tin cậy lâu dài, quota dùng chung hoặc phát hiện mọi biến động intrabar.
