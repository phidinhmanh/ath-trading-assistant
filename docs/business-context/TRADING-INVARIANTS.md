# Bất biến giao dịch ATH

- Status: proposed
- Nguồn: đề xuất người dùng cung cấp ngày 2026-12-05, chưa phê duyệt.

INV là mã nguyên tắc, không thay thế Business Rule. Tiêu chí nghiệm thu và khoảng trống kiểm chứng nằm tại [hợp đồng ATH](rules/ath-contract.md). Không coi danh sách này là bảo đảm của mã hiện tại. “Không tự tăng exposure” vẫn cho phép thực thi OPEN/ADD do trader yêu cầu hợp lệ trong giới hạn đã duyệt.

## INV-001 — Bot không tự quyết định Entry

- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-003, BR-ATH-004.

## INV-002 — Bot không tự tăng exposure

- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-003, BR-ATH-008.

## INV-003 — Không đóng vị thế ngoài phạm vi yêu cầu

- Status: proposed
- Business rules: BR-ATH-001.

## INV-004 — Không vô tình đảo chiều vị thế

- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-007.

## INV-005 — Không tự động nới SL làm tăng rủi ro

- Status: proposed
- Business rules: BR-ATH-003, BR-ATH-008.

## INV-006 — Không coi lỗi API là không có vị thế

- Status: proposed
- Business rules: BR-ATH-005, BR-ATH-008.

## INV-007 — Không báo giao dịch thành công khi chưa xác nhận

- Status: proposed
- Business rules: BR-ATH-007.

## INV-008 — Không thực thi trùng lệnh

- Status: proposed
- Business rules: BR-ATH-007.

## INV-009 — Không trộn dữ liệu Live và Testnet

- Status: proposed
- Business rules: BR-ATH-005.

## INV-010 — Không để vị thế đang quản lý mất bảo vệ mà không xử lý và cảnh báo

- Status: proposed
- Business rules: BR-ATH-008.

## INV-011 — Không tự ý hủy lệnh ngoài quyền quản lý

- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-003, BR-ATH-007.

## INV-012 — Không kế thừa trạng thái của vị thế đã đóng

- Status: proposed
- Business rules: BR-ATH-001, BR-ATH-003, BR-ATH-005.

## INV-013 — Mọi hành động giao dịch phải có Audit Log

- Status: proposed
- Business rules: BR-ATH-007.

## INV-014 — Trader luôn có quyền tiếp quản lại vị thế

- Status: proposed
- Business rules: BR-ATH-003, BR-ATH-007.

## INV-015 — Không lưu API Key trong mã nguồn

- Status: proposed
- Business rules: BR-ATH-006.

## INV-016 — Không khôi phục giao dịch khi chưa đối soát với sàn

- Status: proposed
- Business rules: BR-ATH-005, BR-ATH-007.

## INV-017 — Không mở lệnh qua bot khi quyền truy cập không hợp lệ

- Status: proposed
- Business rules: BR-ATH-004.
