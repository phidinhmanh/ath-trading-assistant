# Thiết kế đề xuất: phân xử Exit và thực thi lệnh

- Status: proposed
- Nguồn: yêu cầu hoàn thiện tài liệu và đề xuất người dùng cung cấp ngày 2026-12-05.
- Implementation status: chưa triển khai; không mô tả kiến trúc bot.py hiện tại.
- Verification status: chưa kiểm thử; tiêu chí tại [test cases](../testing/ACCEPTANCE-CRITERIA.md).
- Quy tắc: BR-ATH-001, BR-ATH-003, BR-ATH-005, BR-ATH-007, BR-ATH-008.
- Câu hỏi: OQ-027 đến OQ-040; thứ tự ưu tiên, ngưỡng thời gian, lease và chính sách khẩn cấp chưa được duyệt.

Xem [kiến trúc tổng thể V1](SYSTEM-OVERVIEW.md) để biết ranh giới triển khai và khởi động.

## Đường đi của một quyết định

SL / Multi TP / Breakeven / Trailing / Profit Guard / Time Stop → Exit Signal Aggregator → Conflict Resolver → Risk Engine → Order Manager → Binance.

Các strategy chỉ tạo intent, không giữ credentials và không gọi API giao dịch. Indicator Exit là điểm mở rộng, không phải feature được cam kết cho giai đoạn đầu. Mọi nguồn có thể làm thay đổi lệnh, gồm Telegram, Pending Order Manager, recovery và emergency, đều đi qua Order Manager; emergency không được bỏ qua phân quyền, chống trùng hoặc đối soát.

Lệnh SL/TP đã nằm trên sàn vẫn có thể tự khớp khi bot dừng hoặc trước khi pipeline hoàn tất. Pipeline là đầu mối duy nhất gửi thao tác của bot, không phải khóa được các sự kiện khớp từ sàn hoặc thao tác của trader.

## Ranh giới trách nhiệm

- **Position Manager:** giữ trạng thái đã đối soát theo environment/account/symbol/position_side và lifecycle_id; không tự suy ra đã đóng từ lỗi API.
- **Entry Limit theo P17 đề xuất:** Position Manager đối soát lượng đã khớp, kể cả khớp một phần, rồi áp dụng điều kiện tiếp quản. Phần chưa khớp nằm ngoài phạm vi quản lý tự động của V1. Pending Order Manager là phần mở rộng sau V1.
- **Strategy:** dùng snapshot, preset version và nguồn giá rõ ràng; tạo yêu cầu CLOSE/REDUCE hoặc điều chỉnh bảo vệ, không tự tăng exposure.
- **Aggregator:** thu gom yêu cầu cùng vòng đời; không quyết định ưu tiên hay gửi lệnh.
- **Conflict Resolver:** loại intent trùng/hết hạn, kiểm quyền sở hữu và phiên bản, chọn/gộp/hoãn/từ chối theo chính sách đã duyệt. Nếu thiếu chính sách xử lý xung đột thì không đoán thứ tự; cảnh báo và giữ bảo vệ sàn.
- **Risk Engine:** kiểm tra quantity còn lại, exposure, quyền, freshness, chế độ tài khoản, nguồn giá, giới hạn và tác động SL. Không tự chọn giới hạn hoặc hành động khẩn cấp.
- **Order Manager:** xác nhận lại snapshot trước gửi, lưu ý định bền vững, cấp định danh chống trùng, thực thi, đối soát kết quả, ghi audit và thông báo đúng môi trường. Đây là đường ghi duy nhất tới sàn của bot.

## Hợp đồng intent tối thiểu đề xuất

Mỗi intent mang intent_id, idempotency_key, môi trường/tài khoản, khóa vị thế và lifecycle_id, nguồn yêu cầu/người yêu cầu, hành động, quantity hoặc yêu cầu cập nhật stop, lý do, preset version, snapshot version, timestamp và thời hạn hợp lệ. Dữ liệu giá mang nguồn Mark/Last, thời điểm dữ liệu và thời điểm nhận. Mức ưu tiên là đầu vào của chính sách cần duyệt, không phải quyền cho strategy tự vượt quyền khác.

Client order ID và idempotency_key phải liên kết bền vững với intent; định dạng phụ thuộc API cần xác minh khi triển khai. Audit không có credentials; ghi nguồn, trạng thái trước/sau, hành động được chọn hoặc từ chối và order/fill liên quan. Không giả định sàn cung cấp thực thi exactly-once cho mọi loại lệnh.

## Phân xử và thực thi

1. Gom theo môi trường, tài khoản và vòng đời; từ chối ý định thuộc vòng đời cũ hoặc quyền quản lý đã bị trader thu hồi.
2. Lấy trạng thái vị thế, lệnh mở và khớp mới nhất; dữ liệu cũ hoặc mâu thuẫn chuyển sang chờ đối soát.
3. Áp dụng chính sách xung đột. Ví dụ TP muốn giảm 25% trong khi Profit Guard muốn đóng hết: không gửi độc lập hai lệnh. Có thể chọn đóng hết hoặc hoãn theo chính sách, nhưng thứ tự chưa được phê duyệt. Không cộng quantity mù.
4. Risk Engine kiểm tra hành động với lượng thực tế và lệnh đang chờ/đang khớp; đặt giới hạn thực thi phù hợp account mode để tránh đảo chiều. Không dùng một cờ reduceOnly như bảo đảm chung cho mọi chế độ tài khoản.
5. Chỉ instance còn quyền thực thi mới lưu intent và gửi. Trước mỗi thao tác kiểm tra phiên bản/trạng thái lại; nếu đã thay đổi thì quay về đối soát/phân xử.
6. Ghi trạng thái gửi và kết quả. API trả thành công chỉ xác nhận mức mà phản hồi thực sự chứng minh; order accepted không đồng nghĩa filled hoặc position closed.
7. Timeout → UNKNOWN → truy vấn bằng định danh và lịch sử liên quan. Không retry tạo lệnh mới trước khi giải quyết bất định. Thông báo cho trader nếu chưa xác định.
8. Partial fill cập nhật cumulative filled, lượng còn lại, vị thế thực tế và các exit khác; khử trùng sự kiện theo order/trade ID. Cancel requested chưa đồng nghĩa canceled; vẫn đối soát các fill đến muộn.

## Trạng thái và nhiều instance

Trạng thái ý định đề xuất: RECEIVED → VALIDATED → PERSISTED → SUBMITTING → ACKNOWLEDGED → PARTIALLY_FILLED/FILLED/CANCELED/REJECTED. UNKNOWN là nhánh bất định có thể phát sinh sau gửi, cần RECONCILING trước quyết định tiếp theo. Trạng thái vị thế tách khỏi trạng thái lệnh.

Chỉ một executor có quyền theo phạm vi môi trường/tài khoản. Lease phải có fencing/version để instance mất quyền không tiếp tục gửi; chỉ khóa trong bộ nhớ không đủ. Do sàn có thể không kiểm tra fencing token của ứng dụng, cần chốt cơ chế gateway/cô lập client và xử lý request đang bay; chưa tuyên bố lease đơn thuần bảo đảm không trùng. Backend, TTL, failover và mức granularity chờ OQ-035.

## Database lỗi, giá cũ và recovery

Không lưu được intent/audit thì không mở đường thực thi thông thường; giữ lệnh bảo vệ trên sàn và báo chế độ suy giảm. Nếu lỗi sau khi sàn đã nhận, phải phục hồi từ order/trade history, không giả định rollback. Kênh cảnh báo ngoài database cần thiết kế khi triển khai; ngoại lệ emergency trong lúc DB lỗi chưa được cấp quyền mặc định.

Startup/reconnect phải đối soát vị thế, lệnh mở, fill lịch sử và vòng đời; thiếu bằng chứng phân biệt vị thế cũ/mới thì giữ trạng thái unresolved, không gán Peak PnL cũ. Giá stale làm dừng quyết định động, không xóa SL sàn. Ngưỡng stale/retry/timeouts/retention chờ chủ dự án duyệt.

Thay SL cần tránh khoảng trống bảo vệ và lệnh dư gây đảo chiều. Cách amend hay đặt-thay-hủy phải được kiểm chứng theo API và account mode; chưa chọn quy trình cố định trong tài liệu này.

## Kill Switch là chính sách riêng

Ba cấp được đề xuất, chưa phê duyệt ý nghĩa cuối cùng: Pause có thể chặn Entry mới nhưng giữ quản lý bảo vệ; Freeze có thể ngừng thay đổi động và giữ SL sàn; Emergency Close thực hiện phạm vi đóng đã xác nhận qua Order Manager. Phải chốt ai kích hoạt, phạm vi tài khoản/vị thế, tác động pending orders, điều kiện thoát chế độ và xác nhận. Không tự dùng các mô tả này làm cấu hình chạy.

## Điều kiện trước triển khai

Chốt OQ liên quan, nguồn giá, phép đo rủi ro, chính sách ưu tiên, authority và failure handling; sau đó triển khai và chạy mô phỏng đồng thời, lỗi lưu dữ liệu, timeout, partial fill, restart và mất quyền executor. Xem [Feature Registry](../FEATURE-REGISTRY.md) để biết dependency. Thiết kế này không phải ADR accepted.
