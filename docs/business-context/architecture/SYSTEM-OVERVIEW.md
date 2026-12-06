# Kiến trúc tổng thể ATH V1

- Status: proposed
- Ngày: 2026-12-05
- Căn cứ: P01–P18 và BR-ATH-001 đến BR-ATH-008. Thiết kế phục vụ chuẩn bị V0.1. Quyết định nghiệp vụ vẫn theo trạng thái trong [Business Policy](../BUSINESS-POLICY.md).

## Thành phần và triển khai

Đề xuất một ứng dụng Python tổ chức thành module, một tiến trình thực thi trên mỗi môi trường, một tài khoản trên mỗi tiến trình. Live và Testnet dùng instance, thông tin xác thực Binance và Telegram, kho dữ liệu, cấu hình và trạng thái chiến lược riêng. Môi trường được gắn lúc khởi động. Chọn môi trường từ giao diện chỉ đổi đích được điều khiển, không đổi cấu hình của tiến trình đang chạy. V0.1 dùng client giả cho Dry Run. Testnet là bước tích hợp riêng sau khi đạt các tiêu chí nền tảng. Live thuộc cổng đánh giá V1.0.

~~~mermaid
flowchart LR
    T[Telegram Owner] --> A[Authorization]
    A --> O[Order Manager]
    B[Binance] --> R[Đối soát]
    R --> D[(Kho trạng thái và audit)]
    R --> P[Position Manager]
    P --> S[Chiến lược thoát lệnh]
    S --> C[Aggregator và Conflict Resolver]
    C --> O
    O --> G[Kiểm tra rủi ro trước gửi]
    G --> E[Exchange Adapter]
    E --> B
    O --> D
~~~

Telegram xác thực User ID, Chat ID và loại chat trước khi đọc dữ liệu tài khoản hoặc nhận ý định giao dịch. Entry trực tiếp trên Binance do luồng đối soát phát hiện. Position Manager quản lý từng vòng đời One-way theo phạm vi và preset. Theo P17, khi lệnh limit khớp một phần, chỉ lượng đã khớp đủ điều kiện tiếp quản. Phần chờ do trader quản lý.

Order Manager nhận ý định từ Telegram hoặc bộ phân xử, kiểm tra lại quyền, môi trường, tài khoản và phiên bản vị thế. Risk Gate xác thực đơn vị, bộ lọc, giới hạn, dữ liệu và tác động lên vị thế trước khi Exchange Adapter gửi lệnh. Chỉ Order Manager được gọi cổng ghi của adapter. Các module đọc dùng cổng đọc riêng. Quy tắc phân xử, retry và khớp một phần nằm trong [thiết kế thực thi](EXIT-EXECUTION.md).

## Dữ liệu và quyền thực thi

Đề xuất SQLite trên đĩa cục bộ, một tệp cho mỗi môi trường. Phạm vi này phục vụ một máy, một executor, với khóa tiến trình độc quyền theo môi trường và tài khoản được giữ suốt vòng đời. Instance thứ hai dùng cùng phạm vi phải dừng trước khi tạo đường ghi. Khóa cục bộ không bảo vệ giữa nhiều máy. Triển khai nhiều máy cần cơ chế thực thi độc quyền và xử lý request đang bay theo OQ-035.

- **Cấu hình và preset:** môi trường, tài khoản, quyền Owner, allowlist, giới hạn và phiên bản preset. Thông tin xác thực lấy từ môi trường triển khai.
- **Ý định và lệnh:** intent ID, khóa chống trùng duy nhất theo phạm vi, client order ID, lệnh sàn nếu có, hành động, số lượng, trạng thái và thời điểm. Cùng một khóa với nội dung khác bị từ chối.
- **Khớp lệnh và đối soát:** trade ID theo phạm vi sàn, lượng khớp tích lũy, mốc đối soát và dữ kiện cho các ý định chưa rõ kết quả. Xử lý phát lại không cộng lượng hai lần.
- **Vị thế và chiến lược:** khóa môi trường, tài khoản, symbol và side, kèm lifecycle ID. Lưu lượng thực tế, quyền tiếp quản, phiên bản preset, lệnh bảo vệ liên quan và trạng thái thoát lệnh. Mở lại cùng symbol có vòng đời mới.
- **Audit:** người hoặc nguồn gửi ý định, quyết định kiểm tra, thay đổi trạng thái và định danh liên quan. Ghi chuyển trạng thái và audit trong cùng giao dịch DB khi có thể. Lưu lượng và giá theo dạng thập phân chính xác.

## Khởi động và phục hồi

1. Đọc và kiểm tra cấu hình, xác định môi trường và tài khoản, lấy khóa executor rồi mở kho dữ liệu. Cổng gửi lệnh bắt đầu ở trạng thái đóng.
2. Kiểm tra schema, nạp các ý định chưa có kết quả cuối, đọc vị thế, lệnh mở và lịch sử khớp cần thiết từ adapter đúng môi trường.
3. Đối soát từng ý định và vòng đời. Thiếu dữ liệu hoặc có sai lệch thì đánh dấu chưa xác định và giữ cổng gửi đóng trong phạm vi bị ảnh hưởng. Ghi trạng thái và cảnh báo cho Owner.
4. Khi đủ dữ kiện và cấu hình, chuyển sang chế độ sẵn sàng tương ứng với môi trường. Khi DB lỗi hoặc mất quyền thực thi, khóa thao tác ghi. Khi giá cũ, dừng quyết định động phụ thuộc giá. Giữ bảo vệ đã có trên sàn.
5. Khi gửi, lưu intent và định danh trước khi gọi sàn. Nếu timeout hoặc tiến trình dừng giữa bước gửi và lưu phản hồi, lần khởi động sau đối soát bằng định danh cũ. Chỉ retry khi đủ bằng chứng và chính sách cho phép.

## Ranh giới V0.1

| Thứ tự | Phần triển khai | Bằng chứng nghiệm thu Dry Run |
| --- | --- | --- |
| 1 | Cấu hình theo môi trường, cổng đọc và ghi giả, kho dữ liệu và khóa executor | Cấu hình sai bị chặn. Instance thứ hai cùng phạm vi không mở được cổng ghi. |
| 2 | Phân quyền Telegram và phản hồi trạng thái | Sai User ID hoặc Chat ID không đọc được thông tin tài khoản và không tạo ý định. |
| 3 | Sizing Decimal, bộ lọc giả lập và Risk Gate tối thiểu | Quantity vi phạm bộ lọc, symbol ngoài allowlist hoặc thiếu giới hạn bắt buộc đều bị từ chối trước adapter. |
| 4 | Order Manager, lưu intent, chống trùng và audit | Gửi lại cùng ý định chỉ tạo một thao tác với adapter giả. DB lỗi trước khi lưu intent dẫn đến không gửi. |
| 5 | Đối soát tối thiểu khi startup và sau timeout | Client giả đã nhận lệnh rồi timeout. Sau restart ATH tìm lại lệnh bằng định danh cũ, không gửi lần hai. |

Position Manager đầy đủ, Auto Adopt và chiến lược Exit thuộc V0.2 trở đi. V0.1 đặt hợp đồng dữ liệu và quyền ghi để các phần này dùng lại. Đối chiếu với [roadmap](../ROADMAP.md) và [tiêu chí nghiệm thu](../testing/ACCEPTANCE-CRITERIA.md). Các ca trên là kế hoạch kiểm thử.

## Quyết định còn mở

SQLite, khóa tiến trình và mô hình một máy là lựa chọn kỹ thuật đề xuất. OQ-035 cần quyết định riêng nếu mở rộng phạm vi triển khai. OQ-006 vẫn cần bằng chứng xử lý khóa và cài đặt. Giới hạn tài chính, thời gian chờ, nguồn giá và thứ tự ưu tiên Exit giữ theo trạng thái trong [danh sách câu hỏi](../OPEN-QUESTIONS.md). V0.1 có thể xây và kiểm thử cổng giả với fixture rõ ràng trong lúc chờ các giá trị vận hành.
