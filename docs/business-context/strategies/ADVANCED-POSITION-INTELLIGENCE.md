# Advanced Position Intelligence — P0 Research

Quy tắc xác nhận: [BR-INTEL-001](../rules/intelligence.md).

## Pipeline và hợp đồng dữ liệu

`collect baseline → collect research → snapshot → baseline commit → research transaction`.

Baseline giữ nguyên trường `candles` 1m. Research tiêu thụ chính trường này; không fetch thêm 1m. Trường `research` có `candles[symbol][timeframe]`, `errors`, `weight`, `requests`, `cutoff`. Nến nghiên cứu cùng dạng `[open_ms, high, low, close]`, nguồn MARK_PRICE. Bốn interval bổ sung là 5m/15m/1h/4h; tối đa 100 nến đóng mỗi khung. endTime và lọc nến dùng snapshot.at đóng băng. Freshness so với open time `(cutoff // interval - 1) * interval`; không so 4h với hạn 120 giây của dữ liệu 1m.

Không network trong apply. Demo giữ lock order Execution.lock → Monitor.lock; không thêm worker đọc ngoài luồng. Module intelligence không import adapter, alerts hoặc execution; chỉ nhận snapshot/state và storage khi lưu kết quả. Hàm ATR thuần được tái sử dụng nhưng wrapper baseline 1m, seed và công thức EWMA giữ nguyên qua golden test.

Research tạo hai bảng riêng theo yêu cầu, không thay baseline schema: research_state giữ JSON state; research_event có ID, môi trường, lifecycle, symbol, side, thuật toán, kind, thời điểm đóng nến, version và body. Khóa có fingerprint toàn bộ tham số cùng version để đổi tham số không kế thừa state cũ. Event ID duy nhất theo khóa đó, thuật toán, loại và thời điểm nến. CUSUM/DC có state riêng và một checkpoint stream chung để xử lý giá/ATR tuần tự. Không xóa dữ liệu nghiên cứu cũ khi đổi config hoặc đóng vòng đời.

Transaction research bắt đầu sau baseline commit. Lỗi tính toán/SQLite được ghi log và hiển thị lỗi Intel riêng; baseline records trả về không bị bổ sung hoặc thay đổi. Một timeframe hỏng không xóa ATR ở các khung khác. Thiếu dữ liệu hợp lệ thì quality UNKNOWN/STALE/WARMING_UP; không chuyển thành tín hiệu an toàn.

## Thuật toán và đơn vị

### ATR đa khung

`TR = max(high-low, |high-close trước|, |low-close trước|)`. ATR14 seed bằng trung bình 14 TR; tiếp theo `(13 × ATR trước + TR mới)/14`. ATR là USDT trên sản phẩm USDⓈ-M. Khoảng cách BUY `(Mark-SL)/ATR`, SELL `(SL-Mark)/ATR`, không có đơn vị; giá trị âm không xác nhận SL đã khớp. Thiếu SL, nhiều SL không xác định mức tham chiếu, trigger không phải MARK_PRICE, ATR=0 hoặc chuỗi không hợp lệ thì giữ reason thích hợp. Các mã chính: ATR_READY, ATR_WARMUP, ATR_STALE, ATR_ZERO, ATR_SL_UNKNOWN, ATR_SOURCE_MISMATCH, ATR_GAP_OR_INVALID.

### Directional CUSUM 1m

`d=1` cho BUY, `d=-1` cho SELL. `x=-d×ln(close/close trước)`, scale dùng `ATR14 trước/close trước`. `S=max(0,S trước+x/scale-k)`. Mặc định thử nghiệm k=0.5, h=5; phát CUSUM_PRESSURE khi S vượt h, CUSUM_EASING khi xuống dưới 0.5h. Không reset mỗi lần phát hiện. Scale lấy ATR đã biết trước nến đang xét; ATR nội bộ được tiếp tục Wilder theo checkpoint, không dùng ATR tương lai. Scale bằng 0/thiếu thì CUSUM_WARMUP.

### Directional Change 1m

Theo dõi cực trị giá đóng. Từ pha tăng, giảm ít nhất delta từ đỉnh xác nhận downturn; từ pha giảm, tăng delta từ đáy xác nhận upturn. Khởi tạo NEUTRAL từ giá lúc quan sát, chỉ xác nhận pha sau khi đạt ngưỡng. Delta mặc định 0.005 (0,5%), chưa chuẩn hóa theo symbol. Sự kiện có DC_ADVERSE_REVERSAL hoặc DC_FAVOURABLE_REVERSAL theo chiều vị thế. Đây là sự kiện giá đóng, không phải xác nhận vị thế đã đảo chiều trên sàn.

### Kaufman ER 1m

`ER=|C_t-C_(t-N)| / Σ|C_i-C_(i-1)|`, N=20. Mặc định ER≥0.6 là TREND, ER≤0.3 là CHOP, giữa hai ngưỡng là MIXED; mẫu số 0 là FLAT. Chiều lấy từ net change, không lấy từ ER. Các mã ER_TREND_FAVOURABLE/ADVERSE, ER_CHOP/MIXED/FLAT/WARMUP. EWMA ratio≥1.5 là xác nhận HIGH riêng; thiếu EWMA không làm mất ER hợp lệ. Đây không phải confidence score hoặc xác suất đảo chiều.

### Vòng đời và khoảng trống

ATR/ER dùng lịch sử thị trường để warm-up. CUSUM/DC khởi tạo checkpoint từ nến mới nhất đã đóng lúc ATH phát hiện vị thế, không phát sự kiện giả cho quá khứ trước quan sát. Thay đổi quantity không reset state giá, nhưng lifecycle mới không kế thừa state cũ. Snapshot lặp không xử lý lại nến. Các nến bù liên tục được xử lý theo thứ tự; event bù quá một nến được đánh dấu historical và không tính thành detection online. Nếu cửa sổ mới không còn nối được checkpoint, reset có CUSUM_GAP/DC_GAP và warm-up lại, không tính return bắc qua lỗ hổng.

## Budget và giới hạn vận hành

Request research dùng channel riêng, tối đa một request/hai weight mỗi collect, 20 weight/60 giây và không quá 20% budget tổng. read() enforce trước request; timeout bổ sung tối đa hai giây, baseline giữ tám giây. Bỏ nghiên cứu nếu baseline có lỗi. Dự phòng vòng baseline tiếp theo gồm positions, hai loại orders, account, CM, toàn bộ trang trades, candles và 20 weight đồng bộ giờ/retry: `5 + (80 nếu có vị thế) + 20 + 5 + 5×history_pages×anchors + 2×symbols + 20`. Nếu reserve vượt weight mỗi vòng hoặc quota phút không đủ, không fetch research. Đây là dự phòng bảo thủ theo chi phí code, không phải khẳng định hạn mức Binance thực tế.

Với ba symbol/anchor, cấu hình mặc định có thể không còn budget để warm-up khung mới; /intel báo thiếu hoặc cũ thay vì tăng budget tự động. Cache vẫn được phục vụ không gọi lại khi chưa có nến mới. 429/418 dùng backoff chung, vì IP/credentials có thể chia sẻ quota bên ngoài tiến trình.

## Cách bật và giao diện

Mặc định Intelligence tắt. Dùng preset Demo đã đóng gói `/app/config/monitor-demo-research.json` cùng ATH_ENVIRONMENT=demo và ATH_MONITORING=true. Preset kế thừa policy alert Demo hiện có, chỉ bổ sung intelligence.enabled=true; tín hiệu mới không tham gia policy đó. Cấu hình intelligence strict, chỉ mode=research, từ chối key lạ hoặc tham số vượt cap. min_candles baseline phải đủ period nghiên cứu vì không được fetch 1m lần hai.

`/intel BTCUSDT BUY`, `/intel BTCUSDT LONG` hoặc `/intel BTCUSDT` khi đúng một side. Nếu hai side thì yêu cầu chỉ rõ; không có vị thế thì không tạo state/event. Owner guard ở ingress giữ nguyên. /status hiển thị INTEL: RESEARCH/OFF độc lập với Alert: SHADOW/đã bật. /intel không phát request Binance, chỉ đọc snapshot đã lưu.

Sau review ngày 2026-12-06, /status và /intel hiển thị health nghiên cứu riêng: WARMING_UP, READY, DEGRADED, BUDGET_BLOCKED (nến bổ sung), NO_POSITIONS; dữ liệu health quá hạn hiển thị STALE và trạng thái cuối. Số vị thế, số vị thế có 1m hợp lệ, reserve/budget và số lần budget bị chặn liên tiếp được lưu trong research_state theo config. Snapshot lặp không tăng counter; restart giữ counter, hết chặn reset về 0. RESEARCH_BUDGET có key budget tường minh trong research errors. Log INFO chỉ phát khi health đổi trạng thái; không tạo alert mới hoặc thay baseline severity. BUDGET_BLOCKED không có nghĩa CUSUM/DC/ER 1m đã tắt.

Mốc bắt đầu quan sát, snapshot và nến DC gần nhất được format ISO theo zone của policy (mặc định Asia/Bangkok, UTC+7); timestamp ms trong SQLite/replay giữ nguyên. Tên event DC đầu tiên khi rời NEUTRAL giữ tương thích, không thay thuật toán hoặc vocabolary trong bản sửa hiển thị. Regression chứng minh tăng/giảm đơn điệu chỉ phát một event xác nhận pha đầu và catch-up liên tục có thể tạo historical=True mà không reset gap.

## Replay và diễn giải kết quả

Schema v1 giữ tương thích. Schema v2 thêm intelligence_config đóng băng, research snapshots, research_labels và research_splits tùy chọn. Splits calibration/evaluation dùng khoảng [start,end), không được chồng lấn. Khi có partition, chỉ tính evaluation trên đúng khoảng đó. Thiếu partition được báo partitioned=false và không đủ điều kiện kết luận dữ liệu đạt tối thiểu.

Mapping detection: chỉ CUSUM_PRESSURE và DC_ADVERSE_REVERSAL đối chiếu ADVERSE_PRICE_MOVE của cùng lifecycle/symbol/side. Match theo observed_at (thời điểm ATH nhận biết), không backdate về nến cũ để cải thiện lead time. Sự kiện thứ hai khớp cùng nhãn là duplicate, không tăng recall; union detection rate khử trùng. Nhãn Protection CRITICAL không phải nhãn áp lực giá. Nhóm raw research events/position-hour bao gồm loại event thuận lợi/phục hồi và được báo riêng theo symbol/side/regime. Valid hours chỉ lấy khoảng quan sát hợp lệ, chặn ở stale timeout.

INSUFFICIENT_DATA nếu chưa có 30 adverse labels đánh giá, tối thiểu 10 mỗi chiều, ba symbol, hai regime đã biết, 100 valid position-hours và các partition thời gian tách biệt. Kể cả đạt số lượng chỉ là DESCRIPTIVE_ONLY, không cấp quyền áp dụng policy thật. Benchmark runtime là tổng thời gian apply đo tại local, không phải latency sàn/Telegram.

## P1 — chỉ nghiên cứu tiếp

- Robust Z-Score/MAD: `(return-median)/MAD` với hiệu chỉnh scale cần đặc tả; thử outlier, heavy-tail, MAD=0, so sánh cảnh báo giả với EWMA. Chưa thêm tín hiệu.
- Time Underwater: đo thời gian PnL<0 và tích phân độ âm từ mẫu đã quan sát, tách tác động thay đổi lượng/gap và ghi missing duration; chưa diễn giải như tuổi toàn bộ vị thế.
- Adaptive Alert Scheduling: đo interruption và detection delay theo replay trước khi đề xuất thay repeat/cooldown. Không thay CRITICAL bypass hoặc ACK hiện tại.
- First Passage Probability: nghiên cứu xác suất chạm SL theo 1h/4h/8h, yêu cầu mô hình, hiệu chỉnh và out-of-sample calibration. Không triển khai số phần trăm dự báo trong P0.
