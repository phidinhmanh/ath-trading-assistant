# Phạm vi bot cũ sau rà soát

Bot cũ chỉ đăng ký truy vấn Testnet và kiểm tra Owner theo User ID, Chat ID và private chat. Cấu hình theo mẫu .env.example. Những hàm giao dịch cũ còn trong nguồn nhưng nằm ngoài điểm vào Telegram. BR-TRADE ghi lại hành vi lịch sử của các hàm đó.

check.py hiện đọc số dư Testnet từ khóa cấu hình qua môi trường. Git ngừng theo dõi .env và giữ bản cục bộ. Khóa cũ vẫn xuất hiện trong lịch sử Git và cần chủ khóa thu hồi. OQ-006 vẫn mở.

ATH Dry Run từ chối cấu hình markets sai kiểu, tránh ghi audit lần nữa khi UNKNOWN giữ nguyên và khử trùng theo client order ID tại adapter giả. UNKNOWN tiếp tục khóa gửi khi thiếu bằng chứng. Chính sách giải quyết thủ công thuộc OQ-028.

Chín ca Dry Run đã chạy thành công. Bot và script truy vấn được kiểm tra cú pháp. Chưa kết nối Telegram hoặc Binance.

## Đọc vị thế Live Portfolio Margin

Khởi chạy bằng python bot.py --portfolio-margin. Cấu hình Telegram Owner và khóa Live trong .env theo .env.example. /positions và /livepnl đọc USDⓈ-M Portfolio Margin từ papi.binance.com, dùng giờ Binance để ký yêu cầu. Thông báo ghi rõ Live Portfolio Margin. Chế độ này chỉ đăng ký truy vấn vị thế và PnL cho Owner Private Chat. Lệnh khởi chạy không có cờ vẫn dùng Testnet. ATH Dry Run tiếp tục có điểm chạy riêng.

Liên quan BR-ATH-004 và BR-ATH-005. Việc đọc bằng Portfolio Margin không xác nhận bất kỳ chính sách thực thi Live nào.

/positions hiển thị từng vị thế theo khối, gồm Contracts, giá vào, mark price, giá trị vị thế, PnL, leverage, giá thanh lý và giờ mở UTC+7. Giá trị vị thế lấy từ notional hoặc tính từ lượng nhân mark price. Trường thiếu hiển thị N/A. Trade Opened dùng openTime nếu có. /livepnl tiếp tục hiển thị PnL.

/balance đọc thông tin tài khoản Portfolio Margin từ GET /papi/v1/account. Các giá trị quy đổi theo USD gồm accountEquity, số dư khả dụng, ký quỹ ban đầu và ký quỹ duy trì. Nếu Binance không trả số dư khả dụng thì hiển thị N/A.

Binance Futures Demo dùng enable_demo_trading(True) trong CCXT. /balance trả lỗi đọc qua Telegram nếu truy vấn thất bại, thay vì hiển thị số dư 0.

## Loại bỏ legacy — 2026-12-06

## Cấu hình môi trường ATH — 2026-12-06

Hiển thị kết quả sau adopt — Approved by: user, in-session, 2026-12-06. Monitor lưu metrics và findings cùng vị thế trong transaction sync để status/positions hiển thị; chỉ dùng snapshot đã đối soát, không truy vấn nến ngoài luồng khi render. /status ghi trạng thái gửi cảnh báo shadow/notify, Coverage, PnL, InitialRisk/R, cực trị quan sát theo đoạn, Giveback/ATR/EWMA và reason codes nổi bật. Demo không hiển thị PM UNKNOWN như lỗi tài khoản mà ghi không áp dụng. Không tự thêm ngưỡng hoặc bật notify. tests/test_bot_entrypoint.py kiểm chứng status sau adopt với SQLite thật, R=0.5, risk=20.00, thiếu ATR=N/A, Coverage NONE và nhãn shadow.

Monitoring env — Approved by: user, in-session, 2026-12-06. ATH_MONITORING=true bật Monitor chỉ đọc cho Demo hoặc Live; false là mặc định, --monitor có thể bật tường minh. ATH_MONITOR_CONFIG và ATH_MONITOR_STATE cung cấp policy và thư mục lưu trữ. Không có policy thì chạy shadow không gửi cảnh báo. Demo dùng DemoSource qua port đọc, không tạo Execution; có binding Demo và thư mục riêng .ath-demo-monitor, Live .ath-live. Không fallback credentials và từ chối state khác môi trường/key. Khóa Demo dùng cùng demo-trading để không chạy song song hai Monitor trên cùng máy. Không bật giao dịch khi bật giám sát. tests/test_bot_entrypoint.py kiểm chứng env boolean, định tuyến adopt, source và state isolation.

Alias bổ sung: `/adpto` cũng chuyển vào `/adopt` giống `/adpot`. Kiểm thử đăng ký handler tại main bảo đảm cả ba lệnh được xử lý trước fallback help; chưa bật Monitor vẫn trả lý do cụ thể, không tiếp quản giả.

Adopt routing update — Approved by: user, in-session, 2026-12-06. Khi chưa bật Monitoring, /adopt và bí danh /adpot báo rõ không khả dụng thay vì rơi vào help. Các lệnh /adopt, /release, /risk trong Monitor nhận BUY/SELL và LONG/SHORT, chuẩn hóa nội bộ LONG/SHORT. Không tự bật giám sát hoặc đường ghi giao dịch. Kiểm chứng tests/test_bot_entrypoint.py: alias và chiều được chuyển đúng vào mutate_position; chế độ không Monitor trả lý do cụ thể.

Chẩn đoán lỗi — Approved by: user, in-session, 2026-12-06. Handler ghi log chi tiết đã che credentials: tên thao tác (không kèm tham số), môi trường, loại lỗi, thông báo, endpoint không query, status gợi ý, causes và code frames không locals. Không thay đổi quyền hoặc retry/gửi lệnh. tests/test_diagnostics.py kiểm chứng thông báo restricted-location còn đọc được trong khi key, token, signature bị che. Không thể khẳng định HTTP status nếu exception không có dữ liệu; không ghi response tài khoản hoặc request headers để chẩn đoán.

Token isolation update — Approved by: user, in-session, 2026-12-06. Demo chỉ đọc và Demo Trading cùng dùng TELEGRAM_DEMO_BOT_TOKEN, không yêu cầu token Live. Live dùng TELEGRAM_BOT_TOKEN. Thiếu token đúng môi trường phải dừng, không fallback; hai token khi cùng cấu hình phải khác nhau. Bản Demo chỉ đọc trước đây dùng token chính cần chuyển biến cấu hình và restart. tests/test_bot_entrypoint.py kiểm chứng Demo không có token Live vẫn hợp lệ và thiếu token Demo không được lấy token Live thay thế.

Approved by: user, in-session, 2026-12-06. Chọn `ATH_ENVIRONMENT=demo|live` hoặc `--environment demo|live` tại startup. Mặc định Demo chỉ đọc; Live là Portfolio Margin chỉ đọc và bắt buộc đủ credentials Live, không fallback. Cờ môi trường tường minh có ưu tiên cao nhất; các cờ tương thích --portfolio-margin / --demo-trading ưu tiên hơn biến môi trường nhưng không được xung đột với --environment. Chỉ --demo-trading cùng policy hợp lệ mới bật thực thi Demo; không phát sinh API ghi Live. Đổi môi trường cần restart. Kiểm chứng: tests/test_bot_entrypoint.py kiểm tra mặc định, ghi đè, giá trị không hợp lệ và xung đột.

Approved by: user, in-session, 2026-12-06. Đã xóa các hàm ghi lệnh legacy không được đăng ký, trailing cũ, chuyển Live/Testnet qua chat và settings.json. /settings và /listsymbols được bỏ vì chỉ mô tả cấu hình legacy không có hiệu lực. bot.py giữ truy vấn chỉ đọc, Owner guard và điểm vào ATH V0.2/V0.3. Lỗi đọc vị thế được chuyển cho error handler, không trả danh sách rỗng giả. BR-TRADE và tài liệu lịch sử vẫn được giữ để truy vết; không dùng làm hợp đồng ATH hiện hành. README được viết lại bằng tiếng Việt; LICENSE Apache 2.0 được giữ và NOTICE ghi nguồn gốc cùng thay đổi. Không sửa lịch sử Git hoặc xóa trạng thái tài khoản.
