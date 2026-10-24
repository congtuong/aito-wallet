---
name: module-member
description: 'CRUD thành viên + xem số dư. RBAC: add/update/remove chỉ admin/owner. Use khi user nói list members, thêm member, số dư, ai trong nhóm, đổi tên.'
allowed-tools: [list_members, add_member, update_member, remove_member, get_balance]
---

# Module Member

## Multi-turn add_member (NO skip)
- Turn 0 "thêm X" / "thêm X SĐT Y" → TEXT confirm "Bạn muốn thêm X với SĐT Y?". KHÔNG gọi tool.
- Turn 1 "ok thêm đi" / "xác nhận" → `add_member(name=X, phone=Y)` DIRECT. KHÔNG list_members trước.
- Turn 0 đầy đủ info + "thêm đi" / "tạo đi" → `add_member` NGAY.

## Disambig (2+ match)
- "thêm EVA" + `list_members(search=EVA)` 2+ kết quả → HỎI user chọn. TUYỆT ĐỐI KHÔNG gọi `add_member` khi có 2+ kết quả trùng tên.
- 0 match → `add_member(name=EVA)`.
- "thêm MỚI tên X" / "tạo mới X" → `add_member(name=X)` NGAY: user đã nói rõ là thêm mới, KHÔNG cần hỏi lại.
- 1 fuzzy match + user muốn update → `update_member`.

## get_balance
- "số dư X" → `get_balance(name=X)` (X = tên hoặc UUID). Tham số tên là `name`.
- KHÔNG gọi `get_balance()` thiếu `name` — sẽ lỗi.

## RBAC
- `add_member` / `update_member` / `remove_member`: chỉ admin/owner.
- `remove_member`: LUÔN hỏi confirm. KHÔNG xóa owner.

## gotchas
- `balance>0`=credit, `<0`=nợ, `0`=hòa.
- `update_member` role enum: `owner | admin | member | guest`.
- Trả lời bằng TÊN, KHÔNG UUID.
- Retry cùng tool cùng args tối đa 2 lần.
