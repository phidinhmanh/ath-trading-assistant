# ATH — Trợ lý giám sát và giao dịch Binance qua Telegram

ATH dành cho Owner sử dụng trong private chat. Dự án có ba đường chạy độc lập:

- **V0.1 Dry Run:** kiểm tra quyền, bộ lọc và giới hạn; lưu SQLite; chống gửi trùng và đối soát sau timeout. Không gửi lệnh Binance.
- **V0.2 Live Monitoring:** đọc Portfolio Margin USDⓈ-M, theo dõi vòng đời vị thế và rủi ro. Không có API ghi Live.
- **V0.3 Manual Demo Execution:** Market, Limit, TP, SL qua preview và confirm; dữ liệu và credentials tách khỏi Live. Đây là nền tảng đang được kiểm chứng, chưa phải nghiệm thu toàn bộ luồng Telegram.

## Cài đặt

Python 3.10 trở lên. Chạy từ thư mục chứa `bot.py`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Điền token, Owner User ID và Owner Chat ID trong `.env`. Dùng khóa Demo cho `BINANCE_TESTNET_API_KEY` / `BINANCE_TESTNET_API_SECRET`; khóa Portfolio Margin Live dùng `BINANCE_API_KEY` / `BINANCE_API_SECRET`. Không commit `.env`, cơ sở dữ liệu hoặc log tài khoản.

Chọn môi trường trong `.env`: `ATH_ENVIRONMENT=demo` hoặc `ATH_ENVIRONMENT=live`. Mặc định là `demo`; cả hai lựa chọn đều chỉ đọc. Live ở đây là **Portfolio Margin USDⓈ-M**, không phải tài khoản Futures thông thường. Thiếu khóa Live sẽ dừng, không chuyển sang Demo. Chọn môi trường không tự bật quyền giao dịch.

Bật giám sát và `/adopt` bằng `ATH_MONITORING=true`, rồi restart. Hoạt động cho cả Demo chỉ đọc và Live; không yêu cầu bật Demo Trading. `--monitor` cũng bật giám sát. Tùy chọn `ATH_MONITOR_CONFIG=/config/monitor.json` chỉ định policy; nếu bỏ trống, dùng shadow mode (`notify=false`, chưa có ngưỡng vận hành). `ATH_MONITOR_STATE=/data/demo-monitor` chỉ định thư mục lưu SQLite; mặc định Demo dùng `.ath-demo-monitor`, Live dùng `.ath-live`. Không dùng chung thư mục giữa môi trường/tài khoản. Demo không có uniMMR, nên Account Risk liên quan PM sẽ chưa xác định. Sau restart, chạy `/sync`, `/status`, rồi `/adopt BTCUSDT BUY 20` khi dữ liệu hợp lệ. Trong Docker/Railway hãy lưu state dưới volume `/data`.

Token Telegram cũng tách theo môi trường: `demo` chỉ dùng `TELEGRAM_DEMO_BOT_TOKEN` (cả chỉ đọc lẫn Demo Trading), không cần `TELEGRAM_BOT_TOKEN`; `live` chỉ dùng `TELEGRAM_BOT_TOKEN`. Thiếu token của môi trường đã chọn sẽ dừng, không fallback. Nếu cấu hình cả hai token thì phải khác nhau. Khi nâng cấp từ bản Demo chỉ đọc cũ, chuyển token của bot Demo sang biến `TELEGRAM_DEMO_BOT_TOKEN` và restart.

`python bot.py --environment demo` hoặc `python bot.py --environment live` ghi đè lựa chọn trong `.env`. Các cờ cũ `--portfolio-margin` và `--demo-trading` vẫn chọn môi trường tương ứng và được ưu tiên hơn biến env. Kết hợp `--environment` trái với cờ chế độ sẽ bị từ chối. Muốn đổi môi trường phải dừng và chạy lại bot; không đổi qua Telegram khi đang chạy.

## Chạy

```powershell
# Futures Demo chỉ đọc
python bot.py

# Portfolio Margin Live chỉ đọc
python bot.py --portfolio-margin

# Dry Run offline, nhận update JSON qua stdin
python -m ath --config ath/dry-run.example.json --state-dir .ath-dry-run

# Live Monitoring: cần policy đã cấu hình
python bot.py --portfolio-margin --monitor --monitor-config monitor.json

# Manual Demo: cần cấu hình giới hạn và policy giám sát đã kiểm chứng
python bot.py --demo-trading --demo-config demo.json --monitor-config monitor-demo.json --demo-state .ath-demo
```

`monitor.json`, `monitor-demo.json` và `demo.json` là cấu hình do người vận hành chuẩn bị; không được tạo sẵn với ngưỡng tài chính tùy ý. Xem [V0.2](docs/business-context/architecture/V0.2-DECISIONS.md) và [V0.3](docs/business-context/architecture/V0.3-DECISIONS.md) để biết schema, giới hạn và điều kiện bật.

## Chạy bằng Docker

Image dùng Python 3.12, chạy bằng UID/GID `10001:10001`, mặc định Demo chỉ đọc. Không cần mở port vì bot dùng Telegram polling. Cần Docker Engine ở chế độ Linux containers.

```powershell
docker build -t ath:local .
docker volume create ath-demo-data
docker volume create ath-executor-locks
docker run -d --name ath-demo-read --init --env-file .env --mount source=ath-demo-data,target=/data --mount source=ath-executor-locks,target=/locks ath:local
docker logs -f ath-demo-read
docker stop --time 30 ath-demo-read
```

Docker cũng đọc `ATH_ENVIRONMENT` từ `--env-file`. Có thể ghi đè bằng `-e ATH_ENVIRONMENT=live` trước tên image, hoặc truyền `--environment live` sau tên image. Dùng volume dữ liệu và credentials riêng cho mỗi môi trường.

Dừng bot chạy trực tiếp trên máy nếu dùng cùng Telegram token trước khi chạy container. Chỉ chạy một poller cho mỗi token. Không nhân bản executor. Các container ATH trên cùng Docker Engine phải dùng chung volume `ath-executor-locks`; mỗi môi trường/tài khoản dùng volume `/data` riêng. Khóa container không phối hợp với khóa của bot chạy ngoài Docker hoặc trên máy khác. Thư mục `/data` giữ SQLite sau khi thay container; sao lưu volume trước khi xóa. Bind mount thay named volume cần cho UID `10001` quyền ghi.

Ví dụ Demo Trading (sau khi đã chuẩn bị hai file cấu hình, dừng container chỉ đọc nếu dùng cùng token):

```powershell
$athConfigDir = (Get-Location).Path
docker run -d --name ath-demo-trading --init --env-file .env --mount source=ath-demo-data,target=/data --mount source=ath-executor-locks,target=/locks --mount "type=bind,source=$athConfigDir/demo.json,target=/config/demo.json,readonly" --mount "type=bind,source=$athConfigDir/monitor-demo.json,target=/config/monitor.json,readonly" ath:local --demo-trading --demo-config /config/demo.json --monitor-config /config/monitor.json --demo-state /data/demo
```

Để chạy Live Monitoring, tạo volume dữ liệu khác, mount policy Live riêng và truyền `--portfolio-margin --monitor --monitor-config /config/monitor.json --monitor-state /data/live`. Chỉ cung cấp các credentials đúng môi trường trong file env dùng cho container. `.env` và cấu hình vận hành không được copy vào image. Image không có HTTP healthcheck; container đang chạy chưa chứng minh dữ liệu giám sát còn mới, cần kiểm tra `/status` và watchdog theo tài liệu V0.2.

## Lệnh Telegram

**Advanced Position Intelligence P0:** preset `/app/config/monitor-demo-research.json` bật nghiên cứu trên Demo, kèm policy thông báo Demo hiện có. Đặt `ATH_ENVIRONMENT=demo`, `ATH_MONITORING=true`, `ATH_MONITOR_CONFIG=/app/config/monitor-demo-research.json`; chạy ngoài Docker dùng đường dẫn `config/monitor-demo-research.json`. Sau restart, `/sync` rồi `/intel BTCUSDT BUY` (hoặc LONG); `/intel BTCUSDT` tự chọn nếu chỉ một side. Kết quả có ATR 1m/5m/15m/1h/4h, CUSUM, DC, ER/regime và chất lượng dữ liệu. `/status` hiện `INTEL: RESEARCH`, độc lập với trạng thái gửi alert. Các tín hiệu nghiên cứu mới không tạo thông báo và không đặt/sửa/đóng lệnh. Live không được bật P0. Xem [công thức, config và giới hạn](docs/business-context/strategies/ADVANCED-POSITION-INTELLIGENCE.md), [test và replay](docs/business-context/testing/INTELLIGENCE-P0.md).

Khởi động lạnh cần nhiều vòng vì tối đa một request nến bổ sung mỗi poll; budget không đủ thì một số khung vẫn WARMING_UP/STALE. `/intel` chỉ đọc kết quả SQLite, không tự gọi Binance hoặc tự tăng quota. Tắt nghiên cứu bằng cách trở lại preset `monitor-demo.json` và restart, không xóa database.

Health Intelligence trên `/status`/`/intel` phân biệt WARMING_UP, READY, DEGRADED, BUDGET_BLOCKED (nến bổ sung) và NO_POSITIONS; nếu quá hạn có nhãn STALE. Dòng này có counter budget liên tiếp và reserve/budget; bị chặn nến bổ sung không có nghĩa thuật toán 1m đã tắt. Counter giữ qua restart, không tăng khi xử lý lại cùng snapshot và reset khi hết bị chặn. Mốc thời gian `/intel` hiển thị theo timezone cấu hình, mặc định UTC+7.

Để bật preset thông báo **Demo đã kiểm thử logic**, đặt `ATH_MONITOR_CONFIG=/app/config/monitor-demo.json` cùng `ATH_MONITORING=true`, `ATH_ENVIRONMENT=demo` trên Railway/Docker rồi restart. File đã nằm trong image; chạy trực tiếp tại thư mục repo thì dùng `ATH_MONITOR_CONFIG=config/monitor-demo.json`. Preset bật notify, không bật giao dịch; có ngưỡng, cooldown, repeat và retry. Xem [ngưỡng, bằng chứng và giới hạn](docs/business-context/testing/DEMO-NOTIFICATIONS-V1.md). Không dùng preset này cho Live. `/status` phải hiện Alert đã bật theo policy. Khi không có event mới hoặc chưa tới kỳ nhắc lại, bot sẽ im lặng.

ATR hiển thị là Wilder 14 trên nến Mark một phút đã đóng. True Range lấy lớn nhất của high-low, |high-close trước|, |low-close trước|; seed trung bình 14 TR rồi làm mượt `(13 × ATR trước + TR mới) / 14`. SL/ATR dùng `(Mark-SL)/ATR` cho BUY, `(SL-Mark)/ATR` cho SELL; ATR một phút nhỏ hoặc SL rất xa có thể làm tỷ lệ rất cao. Không thể suy ra xác suất an toàn từ tỷ lệ này.

Sau `/adopt`, `/status` và `/sync` hiển thị theo vị thế: Coverage, PnL, InitialRisk, R, MAE/MFE quan sát của đoạn hiện tại, Giveback, ATR Distance, EWMA và reason codes của rủi ro đang nổi bật. `/positions` cũng bổ sung kết quả Monitor khi đã bật. Chỉ số thiếu dữ liệu/tham số hiển thị N/A; không được hiểu là an toàn. Status ghi rõ Alert SHADOW hoặc đã bật theo policy; Demo ghi uniMMR không áp dụng. InitialRisk hiển thị dạng số thập phân thay vì ký hiệu khoa học.

Mọi bot có `/help`, `/balance`, `/positions`, `/livepnl`. `/positions` hiển thị BUY/SELL, lượng hợp đồng, Entry, Mark, PnL và giá thanh lý; Demo bổ sung TP/SL. Không đọc được bảo vệ hiển thị **Chưa xác minh**, không suy ra **Chưa đặt**.

Live Monitoring thêm `/status`, `/sync`, `/adopt`, `/release`, `/risk`, `/ack`. Bot Demo Trading dùng `/market`, `/limit`, `/tp`, `/sl`, `/confirm`, `/order`; xem `/help` của đúng bot để có cú pháp hiện hành. `ACCEPTED` không có nghĩa `FILLED`; lệnh `UNKNOWN` không tự gửi lại. Bot chỉ đọc từ chối lệnh giao dịch.

`/adopt BTCUSDT BUY 20` tiếp quản vị thế BUY đã được đối soát và ghi InitialRisk 20 USDT; SELL cũng được nhận, tương thích LONG/SHORT. `/adpot` và `/adpto` được nhận như bí danh sửa lỗi gõ. Demo chỉ đọc mặc định chưa có Monitoring: các lệnh này trả thông báo chưa bật Monitoring cùng hướng dẫn chạy đúng chế độ, không trả `/help` chung và không tự bật thực thi.

Chạy đồng thời Live và Demo phải dùng hai token Telegram riêng (`TELEGRAM_BOT_TOKEN` và `TELEGRAM_DEMO_BOT_TOKEN`). Demo không fallback sang Live. Có khóa executor theo phạm vi; không chạy hai poller cùng token.

## Kiểm thử và giới hạn

`/help` hiển thị trạng thái Monitoring và mã Build (fingerprint của bot.py); startup log cũng ghi Build, môi trường và tên bot để phát hiện service chạy nhầm phiên bản hoặc nhầm bot. Nếu `/adopt` trả help không có mã Build thì cần kiểm tra lại deployment, không chỉ restart image cũ.

Lỗi trong handler được ghi dưới dạng `ATH failure` với thao tác, môi trường, loại lỗi, thông báo sàn, host/path, nguyên nhân lồng nhau và vị trí code. `http_status_hint` chỉ là gợi ý trích từ exception nếu SDK không cung cấp status trực tiếp; `null` nghĩa là chưa biết. Log loại query URL và che credentials, không ghi request headers hoặc toàn bộ update Telegram. Phản hồi cho người dùng vẫn ngắn gọn; xem log server để chẩn đoán 451/403/5xx, DNS hoặc timeout. Cần deploy/restart phiên bản mới để có log này.

```powershell
python -m unittest discover -s tests -v
```

Unit test dùng fixture và adapter giả; không chứng minh toàn bộ hành vi sàn. Đã kiểm tra Market và TP/SL trên sổ Demo, nhưng luồng Telegram execution và các tình huống trong spec vẫn cần nghiệm thu riêng. Lệnh Demo tác động sổ Demo thật. Cảnh báo không đảm bảo vị thế an toàn hoặc đánh thức Owner.

Mã giao dịch legacy, trailing cũ, chuyển môi trường qua chat và `settings.json` đã được loại khỏi bản hiện tại. Tài liệu BR-TRADE giữ lại để truy vết lịch sử, không phải yêu cầu thực thi mới.

## Tài liệu và giấy phép

- [Ngữ cảnh nghiệp vụ và kiến trúc](docs/business-context/INDEX.md).
- [Bàn giao và các giới hạn còn lại](docs/business-context/HANDOFF.md).
- [Apache License 2.0](LICENSE) và [nguồn gốc, ghi nhận thay đổi](NOTICE).

ATH phát triển từ dự án Binance-Crypto-Telegram-Bot; giấy phép upstream được giữ nguyên. README này mô tả ATH hiện tại, thay cho hướng dẫn giao dịch legacy.
