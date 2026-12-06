# Câu hỏi và xung đột cần xác nhận

Không áp dụng thay đổi nghiệp vụ nào trong lần viết tài liệu này. Chủ dự án có thể trả lời theo số ở cuối file.

## OQ-001 — Có chủ ý đóng toàn tài khoản trước mỗi lệnh không?
- Status: open
- Type: question
- Raised: 2026-12-05, khởi tạo tài liệu
- Affects: BR-TRADE-001
- Question or conflict: Đóng mọi symbol hay chỉ symbol được yêu cầu? Nếu đóng thất bại thì có phải chặn lệnh mới và dọn lệnh chờ cũ không?
- Evidence: bot.py: close_all_positions_core và các hàm mở lệnh bỏ qua giá trị trả về.
- Options or proposed default: Chưa chọn; giữ nguyên mã, yêu cầu chủ dự án quyết định phạm vi và điều kiện dừng.
- Owner to decide: chủ dự án
- Resolution: pending

- Proposed resolution (chưa phê duyệt): BR-ATH-001: quản lý độc lập, phân biệt OPEN/ADD/REDUCE/CLOSE/REVERSE; đóng lỗi hoặc chưa xác nhận thì chặn mở phụ thuộc; emergency close toàn tài khoản cần xác nhận.

## OQ-002 — Đơn vị và giới hạn giao dịch mong muốn là gì?
- Status: open
- Type: conflict
- Raised: 2026-12-05, khởi tạo tài liệu
- Affects: BR-TRADE-002
- Question or conflict: Help ghi limit theo USDT nhưng mã nhận coin; README nói tuân thủ bước symbol nhưng mã cố định 0.001. Có cần thống nhất đơn vị, bước và giới hạn số tiền/đòn bẩy?
- Evidence: README.md, bot.py: HELP_MESSAGE, adjust_quantity, buy_limit, sell_limit, get_max_quantity.
- Options or proposed default: Sửa hướng dẫn theo lượng coin hoặc đổi triển khai theo USDT; chưa chọn thay đổi mã.
- Owner to decide: chủ dự án
- Resolution: pending

- Proposed resolution (chưa phê duyệt): BR-ATH-002: Market/Limit mặc định USDT Notional; Margin/Coin ghi rõ; Decimal và exchange filters; giới hạn cấu hình, Full Balance tắt. Chưa có giá trị giới hạn được duyệt.

## OQ-003 — Bảo vệ tự động hay thủ công, theo vị thế nào?
- Status: open
- Type: conflict
- Raised: 2026-12-05, khởi tạo tài liệu
- Affects: BR-TRADE-003
- Question or conflict: README nói mở lệnh kèm TP/SL nhưng mã chỉ có stop bật riêng. Có cần TP, bảo vệ tự động và bám cố định symbol thay vì vị thế đầu tiên?
- Evidence: README.md; bot.py: place_order, start_sl, trailing_sl_task.
- Options or proposed default: Chủ dự án chọn hợp đồng bảo vệ và việc giữ/hủy các lệnh đang có; chưa mặc định phê duyệt hành vi hiện tại.
- Owner to decide: chủ dự án
- Resolution: pending

- Proposed resolution (chưa phê duyệt): BR-ATH-003: Auto Detect/Adopt theo phạm vi và preset, nhiều vị thế; Auto SL/Multi TP/Breakeven/Trailing/Profit Guard; giữ lệnh trader và hỗ trợ override.

## OQ-004 — Ai được điều khiển bot và dùng loại chat nào?
- Status: open
- Type: question
- Raised: 2026-12-05, khởi tạo tài liệu
- Affects: BR-TRADE-004
- Question or conflict: Danh sách user/chat nào được phép giao dịch và đổi Live? Cần hỗ trợ tin channel_post hay chỉ chat cá nhân/nhóm?
- Evidence: bot.py: CHAT_ID bị chú thích, main không lọc quyền, handler đọc update.message.
- Options or proposed default: Xác định allowlist và vai trò; chưa thay đổi quyền trong lần này.
- Owner to decide: chủ dự án
- Resolution: pending

- Proposed resolution (chưa phê duyệt): BR-ATH-004: Owner Private Chat qua User ID + Chat ID; mọi handler kiểm quyền; allowlist symbol toàn bộ; không mặc định nhận tín hiệu group/channel hoặc văn bản LONG/SHORT.

## OQ-005 — Chuyển môi trường và lưu cấu hình như thế nào?
- Status: open
- Type: question
- Raised: 2026-12-05, khởi tạo tài liệu
- Affects: BR-TRADE-005
- Question or conflict: Có cần xác nhận khi bật Live, ngăn tác vụ trailing đi theo client mới và lưu tham số sau restart không?
- Evidence: bot.py: use_live, use_testnet, SETTINGS, trailing_sl_task.
- Options or proposed default: Chốt vòng đời tác vụ/cấu hình trước khi sửa; tài liệu mô tả trạng thái hiện có.
- Owner to decide: chủ dự án
- Resolution: pending

- Proposed resolution (chưa phê duyệt): BR-ATH-005: tách client/storage/state Live và Testnet, xác nhận Live, lưu trạng thái và đối soát trước phục hồi; không hủy SL khi dừng.

## OQ-006 — Thông tin xác thực và khả năng tái lập cài đặt
- Status: open
- Type: question
- Raised: 2026-12-05, khởi tạo tài liệu
- Affects: vận hành và README.vi.md
- Question or conflict: Khóa viết trực tiếp trong check.py đã được thu hồi chưa? Bộ dependency và phiên bản Python nào được xác nhận cài thành công?
- Evidence: check.py chứa khóa trực tiếp; requirements.txt có dòng gộp nhiều tên gói; không tìm thấy .env.example và bộ test.
- Options or proposed default: Chủ sở hữu xác minh/thu hồi khóa nếu còn hiệu lực; sau đó tách cấu hình và chuẩn hóa dependencies trong công việc riêng. Chưa thao tác lên tài khoản hoặc sửa mã.
- Owner to decide: chủ dự án/người quản lý khóa
- Resolution: pending

- Proposed resolution (chưa phê duyệt): BR-ATH-006: xác minh/thu hồi khóa với chủ sở hữu, secrets qua môi trường, chuẩn hóa cài đặt và test; không Live. Vẫn pending cho đến khi có bằng chứng xử lý, không chỉ phê duyệt ý định.

## OQ-007 — Bot có tự tìm Entry không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003, BR-ATH-004
- Question or conflict: Bot có tự tìm Entry không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Không; trader quyết định Entry. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-008 — Có quản lý vị thế mở trực tiếp trên Binance không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003
- Question or conflict: Có quản lý vị thế mở trực tiếp trên Binance không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có, theo phạm vi và quyền được cấu hình. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-009 — Có tiếp quản vị thế tồn tại trước startup không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-001, BR-ATH-003, BR-ATH-005
- Question or conflict: Có tiếp quản vị thế tồn tại trước startup không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có nếu được phép; đối soát và xác định vòng đời trước khi quản lý. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-010 — Bot có tự tăng khối lượng không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-001, BR-ATH-003
- Question or conflict: Bot có tự tăng khối lượng không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Không; chỉ thực thi ADD do trader yêu cầu hợp lệ. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-011 — Có quản lý nhiều symbol đồng thời không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-001, BR-ATH-003
- Question or conflict: Có quản lý nhiều symbol đồng thời không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có, trạng thái và chiến lược độc lập. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-012 — Có hỗ trợ Hedge Mode không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-001
- Question or conflict: Có hỗ trợ Hedge Mode không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: One-way trước; Hedge chưa nằm trong phạm vi ban đầu. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-013 — Trader có thể giành lại quản lý không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003, BR-ATH-007
- Question or conflict: Trader có thể giành lại quản lý không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có; ngừng sửa lệnh khi quyền thuộc trader. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-014 — SL theo giá, phần trăm hay tiền rủi ro?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003, BR-ATH-008
- Question or conflict: SL theo giá, phần trăm hay tiền rủi ro?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Hỗ trợ nhiều cách theo preset; công thức, cơ sở rủi ro và tham số chưa chốt. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-015 — Có chốt lời từng phần không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003
- Question or conflict: Có chốt lời từng phần không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có; tỷ lệ, số mức và xử lý phần dư cần chốt. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-016 — Khi nào dời SL về hòa vốn?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003
- Question or conflict: Khi nào dời SL về hòa vốn?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Theo preset; ngưỡng, phí và định nghĩa hòa vốn cần chốt. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-017 — SL có được tăng rủi ro không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003, BR-ATH-008
- Question or conflict: SL có được tăng rủi ro không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Không tự động nới; trường hợp thao tác thủ công cần chính sách riêng. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-018 — Có bảo vệ theo Peak PnL không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003, BR-ATH-008
- Question or conflict: Có bảo vệ theo Peak PnL không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có; cách tính đỉnh, phí và ngưỡng kích hoạt cần chốt. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-019 — Có thoát lệnh theo thời gian không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003
- Question or conflict: Có thoát lệnh theo thời gian không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Tùy chiến lược; thời gian và điều kiện phải được duyệt. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-020 — Mỗi vị thế có chiến lược khác nhau không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003
- Question or conflict: Mỗi vị thế có chiến lược khác nhau không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Có, preset gắn với vòng đời vị thế. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-021 — Trader ADD/REDUCE thì xử lý thế nào?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-001, BR-ATH-003, BR-ATH-007, BR-ATH-008
- Question or conflict: Trader ADD/REDUCE thì xử lý thế nào?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Tính lại entry, quantity, TP/SL và rủi ro; không tự tăng mức lỗ được phép. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-022 — Không đặt được SL thì làm gì?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-008
- Question or conflict: Không đặt được SL thì làm gì?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Cảnh báo, retry có giới hạn; số lần, thời gian và emergency policy chờ duyệt; không tự mặc định đóng. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-023 — Mất kết nối Binance thì sao?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-005, BR-ATH-007, BR-ATH-008
- Question or conflict: Mất kết nối Binance thì sao?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Giữ bảo vệ trên sàn, coi trạng thái là unknown và đối soát khi kết nối lại. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-024 — Vượt lỗ ngày có tự đóng không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-008
- Question or conflict: Vượt lỗ ngày có tự đóng không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Không mặc định; đề xuất chặn Entry qua bot và cảnh báo; ngưỡng/ngày tính/PnL cần duyệt. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-025 — Bot có sửa TP/SL trader không?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-003, BR-ATH-007, BR-ATH-008
- Question or conflict: Bot có sửa TP/SL trader không?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Không nếu chưa được cấp quyền; cần quy định ranh giới quyền sở hữu. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-026 — Khi nào giao dịch kết thúc?
- Status: open
- Type: question
- Raised: 2026-12-05, mở rộng đề xuất ATH
- Affects: BR-ATH-001, BR-ATH-005, BR-ATH-007
- Question or conflict: Khi nào giao dịch kết thúc?
- Evidence: Đề xuất ATH người dùng cung cấp trong phiên; chưa phải bằng chứng chức năng đã triển khai hoặc được duyệt.
- Options or proposed default: Chỉ sau đối soát xác nhận vị thế đã đóng; dọn lệnh thuộc quyền, đóng vòng đời và không tái dùng trạng thái. Chỉ là đề xuất, chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-027 — Xử lý nhiều chiến lược cùng yêu cầu đóng?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-003, BR-ATH-007, BR-ATH-008; INV-004, INV-008
- Question or conflict: Xử lý nhiều chiến lược cùng yêu cầu đóng?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Một Order Manager thực thi; aggregator và resolver loại trùng, kiểm tra trạng thái. Thứ tự ưu tiên, gộp quantity và quy tắc hoãn cần chủ dự án chốt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-028 — API timeout sau khi gửi lệnh?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-005, BR-ATH-007; INV-007, INV-008, INV-016
- Question or conflict: API timeout sau khi gửi lệnh?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Đối soát trước retry; không mặc định thất bại. Thời gian chờ, cửa sổ đối soát và ngưỡng cảnh báo chưa chốt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-029 — Lệnh khớp một phần thì quản lý thế nào?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-001, BR-ATH-003, BR-ATH-007; INV-003, INV-004, INV-008
- Question or conflict: Lệnh khớp một phần thì quản lý thế nào?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Theo quantity khớp và vị thế thực tế; đối soát cả phần còn chờ. Chính sách giữ/hủy phần dư và dung sai cần xác nhận. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-030 — Trader đóng rồi mở lại cùng symbol?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-001, BR-ATH-003, BR-ATH-005, BR-ATH-007; INV-012, INV-016
- Question or conflict: Trader đóng rồi mở lại cùng symbol?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Mã vòng đời mới; không kế thừa Peak PnL/TP/trailing. Phải xử lý trường hợp bot bỏ lỡ khoảng vị thế bằng 0, không suy đoán chỉ từ quantity hiện tại. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-031 — Trader hủy SL của bot?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-003, BR-ATH-007, BR-ATH-008; INV-010, INV-011, INV-014
- Question or conflict: Trader hủy SL của bot?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Phát hiện, cảnh báo, đối soát quyền; chỉ tái lập nếu chính sách được phép. Không tự ghi đè manual override. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-032 — Dùng Mark Price hay Last Price?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-002, BR-ATH-003, BR-ATH-008; INV-005, INV-010
- Question or conflict: Dùng Mark Price hay Last Price?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Cấu hình rõ nguồn giá cho tín hiệu, PnL và trigger trên sàn; không tự đổi nguồn. Nguồn từng chiến lược chưa chốt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-033 — Đổi preset đang chạy thì sao?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-003, BR-ATH-007, BR-ATH-008; INV-005, INV-014
- Question or conflict: Đổi preset đang chạy thì sao?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Đề xuất yêu cầu xác nhận, gắn phiên bản, không tự tăng rủi ro; xử lý yêu cầu đang chờ và rollback cần chốt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-034 — Database lỗi hoặc không ghi được thì sao?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-005, BR-ATH-007, BR-ATH-008; INV-007, INV-008, INV-010, INV-013, INV-016
- Question or conflict: Database lỗi hoặc không ghi được thì sao?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Dừng thao tác không thể thực thi/ghi nhận an toàn, giữ bảo vệ trên sàn và cảnh báo. Không gửi lệnh mới khi chưa lưu được ý định; đối soát khi phục hồi. Đường khẩn cấp cần chính sách riêng. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-035 — Hai instance bot chạy cùng lúc?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-005, BR-ATH-007; INV-008, INV-009, INV-013
- Question or conflict: Hai instance bot chạy cùng lúc?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Chỉ một đầu mối có quyền thực thi theo phạm vi tài khoản/môi trường; lease và fencing phải ngăn instance cũ tiếp tục. Backend khóa/TTL/failover chưa chốt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-036 — Kill Switch có những cấp nào?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-004, BR-ATH-007, BR-ATH-008; INV-003, INV-010, INV-014, INV-017
- Question or conflict: Kill Switch có những cấp nào?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Đề xuất Pause, Freeze, Emergency Close; phạm vi, thao tác được phép, quyền kích hoạt và xác nhận mỗi cấp cần duyệt; không suy ra Freeze là hủy SL. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-037 — Trader đổi leverage hoặc margin mode?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-002, BR-ATH-003, BR-ATH-008; INV-002, INV-005, INV-014
- Question or conflict: Trader đổi leverage hoặc margin mode?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Đồng bộ và kiểm tra lại rủi ro; không tự đặt lại hoặc mặc định đóng. Chính sách tạm dừng/adopt cấu hình mới cần duyệt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-038 — Giá cũ hoặc feed gián đoạn?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-003, BR-ATH-005, BR-ATH-008; INV-006, INV-010, INV-016
- Question or conflict: Giá cũ hoặc feed gián đoạn?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Dừng quyết định chiến lược động dựa giá cũ, giữ SL trên sàn, cảnh báo và đồng bộ trước tiếp tục. Ngưỡng stale, phục hồi và clock skew chưa chốt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-039 — Vị thế không có preset hợp lệ?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-003, BR-ATH-008; INV-007, INV-010
- Question or conflict: Vị thế không có preset hợp lệ?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: Cảnh báo, không báo đã được bảo vệ; không tự chọn preset. Chính sách tiếp quản/tạm dừng và emergency fallback cần duyệt. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## OQ-040 — Có quản lý Entry Limit đang chờ?
- Status: open
- Type: question
- Raised: 2026-12-05, bổ sung hợp đồng vận hành ATH
- Affects: BR-ATH-001, BR-ATH-002, BR-ATH-003, BR-ATH-007; INV-002, INV-003, INV-008, INV-011
- Question or conflict: Có quản lý Entry Limit đang chờ?
- Evidence: Đề xuất bổ sung người dùng cung cấp trong phiên; không phải bằng chứng mã hoặc phê duyệt.
- Options or proposed default: P17 đề xuất V1 chỉ quản lý lượng đã khớp. Phần còn chờ nằm ngoài phạm vi quản lý tự động. Đối soát partial fill để phát hiện vị thế. Pending Order Manager là phương án mở rộng. Chưa áp dụng lên mã.
- Owner to decide: chủ dự án
- Resolution: pending

## Danh sách xác nhận theo chính sách

Tất cả 40 OQ vẫn open. Chính sách mở rộng P01–P18 được tập hợp tại [BUSINESS-POLICY.md](BUSINESS-POLICY.md); P1–P10 bên dưới là cách đánh số cũ tương ứng P01–P10. Tiêu chí nghiệm thu ở [ACCEPTANCE-CRITERIA.md](testing/ACCEPTANCE-CRITERIA.md), không phải kết quả đã chạy. Có thể trả lời theo P1–P10; chỉ đóng OQ nào đã được trả lời đầy đủ, giữ nguyên phần tham số hoặc bằng chứng còn thiếu.

1. P1 — Entry: Binance và Telegram / chỉ Binance / chỉ Telegram? Liên quan OQ-004, OQ-007, OQ-008.
2. P2 — Phạm vi: nhiều vị thế độc lập / một vị thế toàn tài khoản? OQ-001, OQ-011.
3. P3 — Tiếp quản: tự động theo preset đã bật / xác nhận Telegram / thủ công? OQ-003, OQ-009.
4. P4 — Đơn vị: USDT Notional / Margin / Coin? OQ-002; bổ sung giới hạn vốn và leverage.
5. P5 — Chế độ: One-way trước / cả Hedge? OQ-012.
6. P6 — SL đầu: preset / trader đặt trước / xác nhận từng vị thế? OQ-003, OQ-014.
7. P7 — SL lỗi: retry+cảnh báo+chờ / đóng khẩn cấp theo điều kiện duyệt? OQ-022; cần số lần và khoảng retry.
8. P8 — TP/SL trader: giữ và đồng bộ / tiếp quản khi cấp quyền / tạm dừng? OQ-013, OQ-025.
9. P9 — Trader ADD: tính lại và kiểm tra rủi ro / tạm dừng động, yêu cầu xác nhận? OQ-010, OQ-017, OQ-021.
10. P10 — Phạm vi sàn: Binance Futures trước / nhiều sàn ngay? Liên quan PRODUCT-VISION.md.

Các quyết định chưa được P1–P10 bao phủ phải trả lời riêng: danh tính Owner và allowlist (OQ-004), vòng đời môi trường (OQ-005), bằng chứng thu hồi khóa/cài sạch (OQ-006), tỷ lệ TP, ngưỡng BE/Profit Guard, timeout và thời gian nắm giữ (OQ-015 đến OQ-020), reconnect/lỗ ngày/xác nhận đóng (OQ-023, OQ-024, OQ-026).

Ví dụ trả lời: “P1: cả hai; P2: nhiều vị thế; P3: xác nhận Telegram; OQ-006: chưa thu hồi”. Không suy ra đã phê duyệt các lựa chọn chưa trả lời. OQ-006 chỉ được resolved khi có bằng chứng xử lý thực tế; không ghi khóa thật vào bằng chứng.
