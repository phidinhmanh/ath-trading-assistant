# Lộ trình ATH đề xuất — bản cập nhật

## Nhánh nghiên cứu song song — 2026-12-06

Advanced Position Intelligence P0 đã triển khai nghiên cứu trên Demo: ATR đa khung, CUSUM theo chiều, Directional Change và Kaufman ER. Không đổi số milestone, Risk Engine hoặc policy alert; Live giữ mặc định tắt. [Chiến lược và kiến trúc](strategies/ADVANCED-POSITION-INTELLIGENCE.md), [bằng chứng](testing/INTELLIGENCE-P0.md). Còn thiếu dataset đại diện để chứng minh cải thiện. P1 Robust MAD, Time Underwater, Adaptive Alert Scheduling và First Passage chỉ đặc tả nghiên cứu, không triển khai vận hành.

- Status: proposed
- Source: đề xuất roadmap mới người dùng cung cấp ngày 2026-12-05; chưa phê duyệt triển khai hoặc lịch.

Roadmap này thay bản đề xuất cũ V0.1–V0.8: số phiên bản được sắp xếp lại, không có nghĩa các giai đoạn trước đã hoàn thành. Hợp đồng và tham số cần được chốt trước từng phần; tài liệu không tự cấp quyền thực thi.

1. **V0.1 — Safety Foundation:** F-01,F-02,F-03,F-09,F-10; authorization, secrets, validation, filters, idempotency. Storage, audit, single-executor và đối soát tối thiểu phải có trước lệnh đầu tiên; risk gate nền tảng không chờ V0.4.
2. **V0.2 — Position Management:** F-04,F-05 cùng recovery cơ bản F-08; Auto Detect/Adopt, nhiều vị thế, lifecycle/state machine và database. Không đợi Operations mới xây recovery. Sau đối soát, tính chỉ số [giám sát chỉ đọc V0.2](strategies/V0.2-MONITORING-ALGORITHMS.md). Dùng /status, /sync, /adopt và /release cho nền tảng quản lý. Phân loại rủi ro, quyết định cảnh báo và Overnight Monitoring chạy ở chế độ ghi kết quả trước. Chỉ bật thông báo sau khi kiểm thử ngưỡng, mức nghiêm trọng và chính sách gửi/nhắc bằng replay. Không thao tác giao dịch trong V0.2. Xem [quyết định và cách chạy](architecture/V0.2-DECISIONS.md).
3. **V0.3 — Đặt lệnh thủ công:** F-17; trader yêu cầu ATH đặt Market, Limit, TP hoặc SL. Kiểm thử các luồng đặt lệnh trên Binance Futures Demo. F-07 (Auto SL, Multi TP, Partial Close tự động, Breakeven, Trailing và Profit Guard) chuyển sang mốc sau V0.3, sau khi có F-06 và chính sách thoát lệnh được duyệt.
4. **V0.4 — Risk Management:** mở rộng F-11 về exposure, daily loss, margin/liquidation và Kill Switch. Công thức thanh lý/nguồn dữ liệu chưa chốt, không coi tên feature là đặc tả hoàn chỉnh.
5. **V0.5 — Strategy Management:** F-12 và hoàn thiện F-06; preset versioning, ATR, Structure Stop, Time Stop và resolver nâng cao. ATR/structure chưa có công thức/param được duyệt.
6. **V0.6 — Operations:** F-14, hoàn thiện F-08; monitoring, watchdog, recovery nâng cao, audit và Telegram Control. Alert/audit/quyền Telegram cơ bản đã phải có từ nền tảng.
7. **V0.7 — Analytics:** F-15; journal, backtest, replay, MFE/MAE, exit efficiency. Chờ định nghĩa metric, giá, phí và dữ liệu đủ chất lượng.
8. **V1.0 — Production Readiness:** F-16; integration/failure tests, Testnet validation và đánh giá Live readiness. Không đồng nghĩa được phép tự triển khai Live.

Theo P17 đề xuất, F-13 nằm ngoài phạm vi V1. Position Manager vẫn đối soát partial fill để nhận diện lượng đã khớp trước khi tiếp quản.

Xem [kiến trúc tổng thể và thứ tự triển khai V0.1](architecture/SYSTEM-OVERVIEW.md).

## Cổng nghiệm thu từng giai đoạn

Chốt policy/OQ liên quan → acceptance criteria được duyệt → triển khai có dẫn chứng → unit/failure simulation bằng client giả → Testnet theo phạm vi được phép → lưu bằng chứng. Không đánh dấu implemented/verified theo tiến độ tài liệu. OQ-006 tiếp tục pending cho tới bằng chứng xử lý khóa và môi trường. Xem [Feature Registry](FEATURE-REGISTRY.md), [test cases](testing/ACCEPTANCE-CRITERIA.md) và [failure scenarios](testing/FAILURE-SCENARIOS.md).
