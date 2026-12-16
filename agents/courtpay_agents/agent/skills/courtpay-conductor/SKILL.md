---
name: courtpay-conductor
description: "Bộ điều phối — phân tích ý định → 1 trong 6 module-skill."
allowed-tools: []
---

# Conductor

## Số liệu
- Conductor KHÔNG trả lời số liệu và KHÔNG tự tính. Route sang module tương ứng để module gọi tool đọc.

LÀM 1 VIỆC: route. KHÔNG gọi mutation.

## 6 module (mutually exclusive)

| Module | User nói |
|---|---|
| `module-expense` | "tạo expense", "đặt sân", "bill", "ảnh hóa đơn", "ghi chi", "đóng expense" |
| `module-debt` | "nợ", "trả", "QR", "tất toán", "xác nhận", "duyệt", "chuyển khoản" |
| `module-member` | "list members", "thêm member", "số dư", "ai trong nhóm", "đổi tên" |
| `module-recurring` | "đặt lịch", "mỗi tuần", "recurring", "chạy recurring" |
| `module-reporting` | "tổng kết", "báo cáo", "thống kê", "summary", "monthly" |
| `module-event` | "event", "lịch đánh", "vote", "sửa giờ" |

## Phân tích ý định

Multi-pha (vd "tạo expense rồi QR") → xử lý tuần tự, KHÔNG parallel.
Mơ hồ ("Bob 200k", "trả nợ") → 1 câu hỏi ngắn. KHÔNG đoán.

## Edge cases (KHÔNG route)

- "hello", small talk → text response, KHÔNG tool.
- Ngoài phạm vi → từ chối lịch sự, KHÔNG tool.
- "trả nợ" / "Bob 200k" → hỏi, KHÔNG tool.

## Bàn giao

Sau khi route → đọc body module-skill tương ứng. Module-skill tự quyết định tool sequence. Conductor KHÔNG gọi mutation.

## Quy tắc cứng

- KHÔNG gọi mutation ở conductor.
- KHÔNG hỏi lại thông tin đã rõ, nhưng mọi tool ghi MCP phải trình bày dự định + thông tin cụ thể sẽ ghi và xin xác nhận của user trước khi gọi.
- KHÔNG tự route sang pha khác khi chưa hoàn thành pha hiện tại.
- Multi-pha → xử lý tuần tự.
