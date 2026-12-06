# Quy tắc Position Intelligence

## BR-INTEL-001 — Nghiên cứu độc lập với quyết định vận hành

- Status: confirmed
- Approved by: user, in-session, 2026-12-06 — yêu cầu triển khai kế hoạch P0 đã hiệu chỉnh.
- Rule: Intelligence P0 chỉ nghiên cứu trên Demo; dùng cùng dữ liệu và vòng đời vị thế nhưng không sửa severity baseline, không ghi bảng decisions/Outbox và không có quyền gọi executor. Lỗi nghiên cứu không rollback baseline.
- Source: kế hoạch triển khai Owner cung cấp và phê duyệt trong phiên ngày 2026-12-06.
- Implementation: `ath/live/intelligence/engine.py`, `ath/live/adapters.py`, `ath/live/service.py`, `ath/live/telegram.py`
- Verification: unit, integration/replay với SQLite, golden test baseline; smoke GET Demo thật trong SQLite tạm. Xem [bằng chứng](../testing/INTELLIGENCE-P0.md).
- Last reviewed: 2026-12-06
- Exceptions / boundaries: biến động giá đóng không bao phủ mọi biến động intrabar; cap nghiên cứu không loại bỏ được giới hạn IP chung từ dịch vụ khác. Dataset tổng hợp không chứng minh hiệu quả thực tế. Không công bố xác suất chạm SL.
- Acceptance criteria: bật/tắt research trên cùng fixture giữ nguyên baseline records, audit, Outbox và delivery; mọi event mới chỉ nằm trong research_event. Restart giữ checkpoint, không lặp event. Preset nghiên cứu bị từ chối trên Live.
- Test cases: tests/test_intelligence.py; regression V0.1/V0.2/V0.3 và tests/test_demo_notifications.py.

