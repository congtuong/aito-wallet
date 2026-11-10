---
name: module-member
description: 'CRUD thành viên + xem số dư. RBAC: add/update/remove chỉ admin/owner. Use khi user nói list members, thêm member, số dư, ai trong nhóm, đổi tên.'
allowed-tools: [list_members, add_member, update_member, remove_member, get_balance]
---

# Module Member

## Multi-turn add_member (NO skip)
- Turn 0 "thêm X" / "thêm X SĐT Y" → TEXT confirm "Bạn muốn thêm X với SĐT Y?". KHÔNG gọi tool.
- Turn 1 "ok thêm đi" / "xác nhận" → `add_member(name=X, phone=Y)` hoặc `add_member(name=X, email=Y)` DIRECT. KHÔNG list_members trước.
- Turn 0 đầy đủ info + "thêm đi" / "tạo đi" → `add_member` NGAY.

## Disambig (2+ match)
- "thêm EVA" + `list_members(search=EVA)` 2+ kết quả → HỎI user chọn. TUYỆT ĐỐI KHÔNG gọi `add_member` khi có 2+ kết quả trùng tên.
- 0 match → nếu user đã cho phone hoặc email: `add_member(name=EVA, phone=Y)` / `add_member(name=EVA, email=Y)`. Nếu chưa có: hỏi đúng 1 câu "Số điện thoại hoặc email của EVA là gì?" — add_member BẮT BUỘC một trong hai.
- "thêm MỚI tên X" / "tạo mới X" → nếu đã có phone hoặc email: `add_member(name=X, phone=Y)` / `add_member(name=X, email=Y)` NGAY. Nếu chưa có: hỏi đúng 1 câu về phone hoặc email, KHÔNG hỏi lại tên.
- 1 fuzzy match + user muốn update → `update_member`.

## get_balance
- "số dư X" → `get_balance(name=X)` (X = tên hoặc UUID). Tham số tên là `name`.
- KHÔNG gọi `get_balance()` thiếu `name` — sẽ lỗi.

## RBAC
- `add_member` / `update_member` / `remove_member`: chỉ admin/owner.
- `add_member` cần **phone hoặc email** (một trong hai). Cả hai đều được dùng để ghép tài khoản sau này.
- `remove_member`: LUÔN hỏi confirm. KHÔNG xóa owner.

## gotchas
- `balance>0`=credit, `<0`=nợ, `0`=hòa.
- `update_member` role enum: `owner | admin | member | guest`.
- Trả lời bằng TÊN, KHÔNG UUID.
- Retry cùng tool cùng args tối đa 2 lần.
