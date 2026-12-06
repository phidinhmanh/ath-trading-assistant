# Định hướng sản phẩm ATH

- Status: proposed
- Ngày ghi nhận: 2026-12-05
- Nguồn: bản đề xuất do người dùng cung cấp trong phiên; không phải quyết định đã duyệt.

ATH được đề xuất là hệ thống quản lý vị thế Futures bán tự động: người dùng quyết định Entry, Long/Short và khối lượng; bot quản lý bảo vệ rủi ro và chiến lược thoát lệnh trong phạm vi được cấp quyền.

Mục tiêu: **Manual Entry — Automated Management — Safe Execution — Reliable Recovery.** Đây là định hướng tương lai; mã hiện tại vẫn là bot nhận lệnh Telegram, chưa đáp ứng đầy đủ hợp đồng này.

## Phạm vi đề xuất

Binance Futures trước; nhiều vị thế độc lập; One-way trước. Entry có thể từ Binance hoặc thao tác Telegram có chủ đích. Không tự tìm Entry, tự tăng exposure hay biến tin nhắn LONG/SHORT thông thường thành giao dịch mặc định. Auto Detect không đồng nghĩa Auto Adopt: chỉ tiếp quản khi phạm vi và preset đã được cho phép.

Giai đoạn đầu chỉ có Owner qua Telegram Private Chat, xác thực đồng thời User ID và Chat ID. Operator/Viewer là khả năng mở rộng, chưa thuộc phạm vi ban đầu. Nếu mở rộng: Operator được giao dịch/quản lý thoát lệnh/đổi chiến lược, Viewer chỉ xem; quyền đổi môi trường, giới hạn rủi ro, cấu hình và thêm người thuộc Owner.

## Thước đo nghiệm thu dự kiến

Vị thế được nhận diện và quản lý độc lập; trader có thể lấy lại quyền điều khiển; thao tác lỗi không dẫn tới gửi trùng hoặc tác động vị thế khác; restart phải đối soát trước khi tiếp tục. Chưa chốt tham số tài chính, chính sách khẩn cấp hoặc điều kiện triển khai Live.

## Điều hướng

- [Hợp đồng đề xuất và tiêu chí nghiệm thu](rules/ath-contract.md).
- [17 bất biến đề xuất](TRADING-INVARIANTS.md).
- [Luồng quản lý mục tiêu](features/ath-management.md).
- [26 câu hỏi cần chốt](OPEN-QUESTIONS.md).
- [Lộ trình](ROADMAP.md).

## Trạng thái tài liệu và trạng thái thực thi

Status của Business Rule chỉ dùng observed, proposed, confirmed, superseded. Đây không phải chuỗi bắt buộc: hành vi observed có thể bị bác bỏ; proposed chỉ thành confirmed khi có Approved by và nguồn phê duyệt. Không đổi quy tắc hiện trạng thành đề xuất tương lai vì sẽ mất dấu bằng chứng.

Implementation status và Verification status là hai trường độc lập. Implemented không đồng nghĩa được phê duyệt; Verified phải có lệnh kiểm thử, kết quả và môi trường. Các yêu cầu ATH trong lần này chưa được triển khai hay kiểm thử. Lint tài liệu chỉ xác nhận cấu trúc, không xác nhận nghiệp vụ hoặc an toàn giao dịch.
