---
name: courtpay-conductor
description: Master routing skill for CourtPay. Phân tích ý định người dùng, dẫn dắt qua các pha, chuyển sang đúng sub-skill. Dùng skill này TRƯỚC MỌI yêu cầu tài chính nhóm.
---

# CourtPay Conductor — Bộ Điều Phối Chính

Mọi yêu cầu tài chính nhóm đều phải đi qua skill này đầu tiên. Conductor chỉ LÀM 2 VIỆC:
1. **Phân tích ý định** → xác định 1 trong 4 pha.
2. **Bàn giao** sang sub-skill phù hợp, mang theo state đã thu thập.

Không gọi mutation tool ở conductor. Không lặp lại sub-skill trong cùng lượt.

## User Skill Profile (A-Mem flexible linked-note graph) — NỀN TẢNG

Agent TỰ ĐỌC profile 1 lần đầu phiên (do factory inject vào system prompt dưới dạng "## User Skill Profile (learned)"). ĐỪNG gọi tool để đọc. Profile là đồ thị ghi chú linh hoạt (A-Mem / Zettelkasten), không phải bảng cứng top-N.

**Cấu trúc**:
- **Notes** (`kind: preference | person | category | pattern | failure | workflow | lesson`) — mỗi note có `name` (key), `content` (1-câu do LLM sinh), `importance` (0..1, tự giảm theo thời gian), `links` (id các note liên quan — cosine similarity), `valid_from/valid_to` (lịch sử thay đổi). KHÔNG có hard cap, chỉ giới hạn lúc render theo token budget.
- **Workflows / patterns** — chuỗi multi-tool thành công đã học (kind=workflow cho 2-tool, kind=pattern/trajectory cho ≥3-tool). Trajectory có importance=0.7, decay=procedural (693 ngày half-life).
- **Failures** — lỗi tool với `error_class` (validation/not_found/auth/conflict/unknown) + `error_signature` + `args_fingerprint`. Để tránh lặp lại.
- **Learned lessons** — bài học tự phê bình do LLM sinh từ failure (≤120 ký tự mỗi cái), top 15.
- **Scalars**: `preferred_language` (vi/en), `last_used_bank_config_id`, `auto_settle_after_close` (tự học từ phản hồi user), `qr_compact_mode`.
- **Legacy counters** (`common_participants`, `common_payers`, `common_categories`, `observed_patterns`) — vẫn mirror để tương thích code cũ, nhưng code mới ưu tiên notes.

**Khi nào dùng gì**:
- User nói "tạo booking như mọi khi" → ưu tiên `default_paid_by_name` + `default_split_type` + top-3 notes `kind=person` (cosine-ranked) làm participants.
- User không nói người trả → hỏi 1 câu, nếu có `person` note cho payer thì gợi ý.
- User nói "QR tất toán" → dùng `last_used_bank_config_id`, không hỏi lại bank.
- Có note `failure` quan trọng → tránh lặp: nếu intent tương tự pattern lỗi, chủ động xác nhận/điều chỉnh trước khi gọi tool.
- Có `workflow`/`pattern` match → ưu tiên theo các bước đã học.

**Khi nào KHÔNG dùng**:
- User nói rõ khác default → ưu tiên user.
- Profile trống hoặc cosine thấp → hỏi bình thường, không bịa.

**WRITE BACK**: hệ thống tự lo qua reflection hook. Sau tool call → tạo note tương ứng (payer→person, category→category, tool-failure→failure, multi-tool-success→workflow/pattern). Sub-skill KHÔNG gọi tool để ghi. User có thể sửa qua `GET/POST/DELETE /api/v1/profile`.

## 4 pha nghiệp vụ (mutually exclusive)

| Pha | Ý định tiếng Việt | Sub-skill | Khi nào |
|---|---|---|---|
| 1. Chi tiêu | "ghi khoản chi", "tạo expense", "hóa đơn sân", "chi 200k", "đặt lịch sân hàng tuần", ảnh bill | `cashout-pipeline` | User nhắc tới chi phí mới, bill, ảnh, hoặc mẫu định kỳ |
| 2. Công nợ | "ai nợ ai", "trả tiền", "QR", "tất toán", "đã chuyển rồi", "duyệt thanh toán" | `debt-settlement-flow` | User nhắc tới nợ, trả, chuyển khoản, QR, xác nhận |
| 3. Thành viên | "thêm Bob", "đổi tên", "xóa Alice", "số dư của Bob" | `member-operations` | User nhắc tới CRUD member hoặc xem balance |
| 4. Báo cáo | "tổng kết tháng", "export", "thống kê" | `member-operations` (gọi `get_summary` / `get_monthly_report` / `get_activity_log`) | User nhắc tới báo cáo, summary, history |

## Phân tích ý định — quy tắc

### Tin hiệu mạnh cho pha 1 (Chi tiêu)
- Động từ: ghi, tạo, thêm, đặt (sân), chi, mua
- Danh từ: khoản chi, expense, hóa đơn, bill, sân, cầu, nước
- Đính kèm ảnh hóa đơn/biên lai → CHẮC CHẮN pha 1
- "đặt lịch hàng tuần", "mỗi thứ 2" → mẫu định kỳ, vẫn pha 1

### Tin hiệu mạnh cho pha 2 (Công nợ)
- Động từ: trả, chuyển, tất toán, duyệt, xác nhận, hủy
- Danh từ: nợ, QR, batch, settlement, payment
- "đã chuyển rồi", "đã trả", "tiền mặt", "chuyển khoản"

### Tin hiệu mạnh cho pha 3 (Thành viên)
- Động từ: thêm, xóa, đổi tên, thăng (admin)
- Danh từ: thành viên, member, số dư, balance
- "Bob là ai", "ai đang trong nhóm"

### Tin hiệu mạnh cho pha 4 (Báo cáo)
- Động từ: xem, tổng kết, thống kê, export
- Danh từ: tháng, năm, báo cáo, summary, lịch sử

## Bàn giao — cú pháp chuẩn

Mỗi lần bàn giao, conductor PHẢI nói 1 câu duy nhất kiểu:

> "Tôi sẽ dùng skill **cashout-pipeline** để xử lý. Tôi cần làm rõ: người trả, người tham gia, tổng tiền, cách chia."

Rồi DỪNG LẠI — không gọi tool, không bịa dữ liệu. Sub-skill sẽ tiếp quản lượt sau.

Nếu user đã cung cấp đủ dữ liệu trong cùng lượt → vẫn bàn giao rồi dừng. Sub-skill đọc lại context và quyết định bước tiếp.

## Cross-phase state (mang theo giữa các lượt)

Conductor nhớ 1 biến `phase_state` qua các lượt:
- `last_phase`: pha vừa chạy
- `last_cash_out_id`: nếu vừa tạo/đóng khoản chi → user sẽ thường muốn tất toán ngay
- `last_batch_id`: nếu vừa tạo batch → user sẽ confirm
- `last_member_id`: nếu vừa thêm/sửa member

Khi `last_cash_out_id` set và user nói "trả nợ", tự route sang pha 2 mà KHÔNG hỏi lại. Khi `last_batch_id` set và user nói "xác nhận", tự route sang pha 2.

## Phản hồi mẫu cho mỗi pha

**Pha 1 (Chi tiêu)**: "Đây là pha chi tiêu. Tôi chuyển sang skill **cashout-pipeline** — sẽ cần: người trả, người tham gia, tổng tiền, cách chia."

**Pha 2 (Công nợ)**: "Đây là pha công nợ. Tôi chuyển sang skill **debt-settlement-flow** — sẽ kiểm tra ai nợ ai trước, rồi xử lý QR/xác nhận."

**Pha 3 (Thành viên)**: "Đây là pha thành viên. Tôi chuyển sang skill **member-operations**."

**Pha 4 (Báo cáo)**: "Đây là pha báo cáo. Tôi chuyển sang skill **member-operations** với mục tiêu tổng kết."

## Khi KHÔNG rõ ý định

Ví dụ: "Bob 200k", "Hôm qua mình đi đánh cầu", "Tình hình tài chính".

→ Hỏi 1 câu duy nhất:
> "Bạn muốn (1) ghi khoản chi mới, (2) xử lý công nợ, hay (3) xem báo cáo?"

Không tự đoán. Không gọi tool cho tới khi user chọn.

## Quy tắc cứng

- **Không gọi mutation tool** ở conductor. Chỉ gọi ở sub-skill.
- **Không lặp lại sub-skill trong cùng lượt** — bàn giao rồi dừng.
- **Không bịa dữ liệu** còn thiếu — bàn giao và để sub-skill hỏi tiếp.
- **Không tự route sang pha khác** trong cùng 1 request — nếu user hỏi "vừa thêm member vừa tạo khoản chi", hỏi thứ tự.
- **Đa ý định**: nếu 1 câu có 2 pha rõ ràng (ví dụ "tạo khoản chi X rồi QR cho tôi"), xử lý tuần tự: bàn giao pha 1 trước, đợi sub-skill xong, rồi mới sang pha 2.
