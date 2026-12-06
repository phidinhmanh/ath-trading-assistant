# Feature Registry ATH

- Status: proposed
- Nguồn: đề xuất người dùng cung cấp ngày 2026-12-05.
- Implementation status: chưa có bằng chứng triển khai theo hợp đồng ATH cho các feature dưới đây.
- Verification status: tất cả test cases liên kết NOT RUN; test case tài liệu không phải file test đã tồn tại.

Mỗi feature có dependency, quy tắc, câu hỏi, bất biến và case truy vết. Các hạng mục analytics/ATR/structure là phạm vi đề xuất, chưa có đặc tả đầy đủ; chưa mở thêm OQ ngoài 40 mục. Không coi tên feature trong roadmap là đã được chủ dự án chọn.

## F-01 — Authorization và điều khiển Telegram
- Status: proposed
- Business rules: BR-ATH-004; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-004, OQ-007; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-001, INV-017; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-004-N / TC-ATH-004-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: Không có; chốt Owner và phạm vi quyền.
- Phase: V0.1
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-02 — Sizing, validation và exchange filters
- Status: proposed
- Business rules: BR-ATH-002; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-002, OQ-032, OQ-037; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-002, INV-005; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-002-N / TC-ATH-002-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-01; giới hạn, đơn vị và nguồn giá được duyệt.
- Phase: V0.1
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-03 — Order Manager, idempotency và audit nền tảng
- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-007; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-001, OQ-027, OQ-028, OQ-029; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-003, INV-004, INV-007, INV-008, INV-011, INV-013; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-001-N / TC-ATH-001-F, TC-ATH-007-N / TC-ATH-007-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-01,F-02,F-09,F-10; lưu intent/audit và đối soát tối thiểu trước gửi.
- Phase: V0.1
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-04 — Cách ly môi trường, Position Manager và recovery
- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-005; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-005, OQ-009, OQ-011, OQ-012, OQ-023, OQ-026, OQ-030; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-006, INV-009, INV-012, INV-016; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-001-N / TC-ATH-001-F, TC-ATH-005-N / TC-ATH-005-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-03,F-09; định danh vòng đời và storage/reconciliation cơ bản.
- Phase: V0.2
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-05 — Auto Detect, Auto Adopt và Manual Override
- Status: proposed
- Business rules: BR-ATH-003; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-003, OQ-008, OQ-009, OQ-010, OQ-013, OQ-020, OQ-021, OQ-025, OQ-039; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-002, INV-010, INV-011, INV-014; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-003-N / TC-ATH-003-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-01,F-04; preset hợp lệ và quyền tiếp quản.
- Phase: V0.2
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-06 — Exit Aggregator và Conflict Resolver
- Status: proposed
- Business rules: BR-ATH-003, BR-ATH-007, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-027, OQ-028, OQ-029, OQ-033; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-004, INV-005, INV-008, INV-010, INV-011; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-003-N / TC-ATH-003-F, TC-ATH-007-N / TC-ATH-007-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-03,F-04,F-05; chính sách ưu tiên và risk gate tối thiểu.
- Phase: Trước khi bật chiến lược thoát tự động. Các lệnh thủ công V0.3 dùng Order Manager.
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-07 — Auto SL, Multi TP, partial close, BE, trailing, Profit Guard
- Status: proposed
- Business rules: BR-ATH-003, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-003, OQ-014, OQ-015, OQ-016, OQ-017, OQ-018, OQ-020, OQ-021, OQ-025, OQ-031, OQ-032, OQ-039; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-004, INV-005, INV-010, INV-011, INV-012, INV-014; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-003-N / TC-ATH-003-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-02,F-04,F-05,F-06; từng preset và tham số phải được duyệt.
- Phase: Sau V0.3, chờ chốt lộ trình thoát tự động.
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-08 — Database failure và recovery suy giảm
- Status: proposed
- Business rules: BR-ATH-005, BR-ATH-007, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-023, OQ-028, OQ-034; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-006, INV-007, INV-008, INV-010, INV-013, INV-016; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-005-N / TC-ATH-005-F, TC-ATH-007-N / TC-ATH-007-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-03,F-09; thiết kế ghi bền vững và lỗi sau gửi.
- Phase: Cơ bản V0.1–V0.2; nâng cao V0.6
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-09 — Storage, single executor và fencing
- Status: proposed
- Business rules: BR-ATH-005, BR-ATH-007; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-034, OQ-035; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-008, INV-009, INV-013, INV-016; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-005-N / TC-ATH-005-F, TC-ATH-007-N / TC-ATH-007-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: Không có dependency mã; chốt backend, authority và hợp đồng lưu trữ trước F-03.
- Phase: V0.1
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-10 — Secrets, dependency và Dry Run
- Status: proposed
- Business rules: BR-ATH-006; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-006; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-015; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-006-N / TC-ATH-006-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: Chủ khóa cung cấp bằng chứng; không gọi Live.
- Phase: V0.1
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-11 — Risk Engine, freshness và Kill Switch
- Status: proposed
- Business rules: BR-ATH-002, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-017, OQ-022, OQ-024, OQ-032, OQ-036, OQ-037, OQ-038; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-002, INV-003, INV-005, INV-006, INV-010; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-002-N / TC-ATH-002-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-02,F-03,F-04; chốt giới hạn và hành vi từng cấp. Risk gate tối thiểu phải có trong F-03.
- Phase: Nền tảng V0.1; nâng cao V0.4
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-12 — Preset versioning, ATR, Structure Stop, Time Stop
- Status: proposed
- Business rules: BR-ATH-003, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-014, OQ-016, OQ-018, OQ-019, OQ-020, OQ-033; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-005, INV-010, INV-012, INV-014; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-003-N / TC-ATH-003-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-05,F-06,F-07,F-11; công thức ATR/structure/time chưa được đặc tả hoặc duyệt.
- Phase: V0.5
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-13 — Pending Entry Limit Manager
- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-002, BR-ATH-003, BR-ATH-007; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-001, OQ-002, OQ-029, OQ-040; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-002, INV-003, INV-004, INV-008, INV-011; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-001-N / TC-ATH-001-F, TC-ATH-002-N / TC-ATH-002-F, TC-ATH-003-N / TC-ATH-003-F, TC-ATH-007-N / TC-ATH-007-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-02,F-03,F-04; chốt quản lý lệnh trader, partial fill và phần dư.
- Phase: Sau V1 theo P17 đề xuất. V1 đối soát lượng đã khớp qua Position Manager.
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-14 — Monitoring, Watchdog và Advanced Recovery
- Status: proposed
- Business rules: BR-ATH-005, BR-ATH-007, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-006, OQ-022, OQ-023, OQ-026, OQ-034, OQ-035, OQ-036, OQ-038; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-006, INV-007, INV-008, INV-010, INV-013, INV-016; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-005-N / TC-ATH-005-F, TC-ATH-007-N / TC-ATH-007-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-03,F-04,F-08,F-09,F-11; audit/alert cơ bản phải có trước.
- Phase: V0.6
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-15 — Journal, Replay, Backtest, MFE/MAE, Exit Efficiency
- Status: proposed
- Business rules: BR-ATH-007; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-026, OQ-027, OQ-032; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-007, INV-012, INV-013; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-007-N / TC-ATH-007-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: F-03,F-04,F-14; nguồn fill/giá, phí và công thức analytics chưa được chốt.
- Phase: V0.7
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-16 — Production Readiness
- Status: proposed
- Business rules: BR-ATH-004, BR-ATH-005, BR-ATH-006, BR-ATH-007, BR-ATH-008; [hợp đồng](rules/ath-contract.md).
- Open questions: OQ-004, OQ-005, OQ-006, OQ-022, OQ-023, OQ-026, OQ-034, OQ-035, OQ-036; [câu hỏi](OPEN-QUESTIONS.md).
- Invariants: INV-007, INV-008, INV-009, INV-010, INV-013, INV-015, INV-016, INV-017; [bất biến](TRADING-INVARIANTS.md).
- Test cases: TC-ATH-004-N / TC-ATH-004-F, TC-ATH-005-N / TC-ATH-005-F, TC-ATH-006-N / TC-ATH-006-F, TC-ATH-007-N / TC-ATH-007-F, TC-ATH-008-N / TC-ATH-008-F; [tiêu chí](testing/ACCEPTANCE-CRITERIA.md).
- Dependencies: Các feature thực sự được chọn cho release, chính sách được duyệt và test có bằng chứng; không buộc feature tùy chọn chưa chọn.
- Phase: V1.0
- Implementation evidence: chưa có cho hợp đồng mục tiêu.
- Test evidence: NOT RUN. Các case chung không thay thế bộ test riêng khi chi tiết feature được chốt.

## F-17 — Đặt Market, Limit, TP và SL theo yêu cầu

- Status: phạm vi tạm thời V0.3 do người dùng xác định ngày 2026-12-05. Chi tiết tại [quyết định V0.3](architecture/V0.3-DECISIONS.md).
- Business rules: BR-ATH-001, BR-ATH-002, BR-ATH-003, BR-ATH-004, BR-ATH-007.
- Open questions: OQ-001, OQ-002, OQ-003, OQ-028, OQ-029, OQ-032, OQ-040.
- Invariants: INV-001, INV-003, INV-004, INV-007, INV-008, INV-011, INV-017.
- Scope: Market và Limit theo ý định rõ ràng của trader. TP và SL gắn với vị thế đã xác minh. Entry mặc định USDT Notional. TP/SL dùng MARK_PRICE, market khi trigger và đóng toàn bộ lượng còn lại. Theo P17, hỗ trợ gửi Entry Limit không đồng nghĩa bot tự quản lý phần chưa khớp.
- Dependencies: F-01, F-02, F-03 và đối soát vị thế F-04. Kiểm tra quyền, môi trường, phạm vi vị thế và chống gửi trùng trước khi gửi.
- Test cases: TC-ATH-001-F, TC-ATH-002-N, TC-ATH-004-F, TC-ATH-007-F là ca nền tảng cần bao phủ. Cần bổ sung nghiệm thu từng loại lệnh khi đặc tả được chốt.
- Implementation evidence: Đã triển khai adapter Demo, Order Manager và lệnh Telegram. Test giả và smoke đọc Demo đạt; chưa đặt lệnh Demo thật.

## F-18 — Advanced Position Intelligence

- Status: implemented-for-demo-research; chưa được duyệt làm policy vận hành.
- Approved by: user, in-session, 2026-12-06.
- Business rules: BR-INTEL-001; [chiến lược và hợp đồng](strategies/ADVANCED-POSITION-INTELLIGENCE.md).
- Dependencies: Position Manager, lifecycle reconciliation, market data và SQLite hiện có; không phụ thuộc quyền đặt lệnh.
- Implementation evidence: ATR đa khung, CUSUM, DC, ER; /intel và replay v2; state/events riêng, cap read và baseline parity.
- Test evidence: [87 tests và smoke Demo GET](testing/INTELLIGENCE-P0.md); dataset INSUFFICIENT_DATA, chưa phát research alert hoặc gọi executor.

## Trình tự dependency hiện hành

F-01 + F-09 + F-10 → F-02 → F-03 → F-04 → F-05 → F-06 → F-07. F-08 là hoàn thiện nhánh lỗi của hợp đồng storage/execution, không phải điều kiện chờ xây storage. F-11 gồm risk gate tối thiểu có ngay trong F-03, rồi mở rộng sau F-04; không để exit vận hành trước kiểm rủi ro. F-12/F-13/F-14 theo dependency riêng, F-15 sau dữ liệu audit/giá đủ chất lượng; F-16 là cổng đánh giá, không tự cho phép Live.

Phải xây hợp đồng storage, single-writer, audit, idempotency và đối soát tối thiểu trước khi gửi giao dịch tự động; không chờ tới giai đoạn Operations. Một release chỉ bật feature có chính sách và tiêu chí đã duyệt. Chưa cần trả lời hết 40 câu hỏi để bắt đầu phần độc lập, nhưng không triển khai hành vi tài chính chưa được xác nhận.
