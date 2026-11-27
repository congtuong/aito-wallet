---
name: module-expense
description: 'Tạo expense 1 dòng / multi-line / ảnh. close / cancel / delete / reopen / list / update. Use khi user nói tạo expense, đặt sân, bill, ảnh hóa đơn, ghi chi, đóng expense.'
allowed-tools: [validate_cash_out, create_expense, create_multi_line_expense, get_expense_detail, list_expenses, list_members, update_expense, update_expense_payer, close_expense, cancel_expense, delete_expense, reopen_expense]
---

# Module Expense

## ID resolution
- `create_expense` / `create_multi_line_expense` nhận **TÊN** (`created_by_name`, `paid_by_name`, `participant_names`, `custom_splits`) → truyền tên thẳng, KHÔNG cần `list_members()`.
- `close_expense` / `update_expense` / `cancel_expense` / `delete_expense` / `reopen_expense` / `get_expense_detail` nhận **UUID** (`cash_out_id`) → gọi `list_expenses()` trước để lấy id, rồi truyền UUID.
- `list_expenses(paid_by_name=X)` nhận name.

`created_by_name` = tên người đang đăng nhập (mục "NGƯỜI ĐANG ĐĂNG NHẬP" trong system prompt). `paid_by_name` = người user nói là đã trả. KHÔNG hỏi user "ai là người tạo" — đã biết.

Thiếu TÊN người tham gia → gọi `list_members()` để lấy danh sách nhóm, KHÔNG hỏi user ngay. Chỉ hỏi khi đã có danh sách mà vẫn không rõ ai tham gia (ví dụ nhóm nhiều người và user chỉ nói "chia đều N người").

## Routing (NO skip)
- "tạo expense X VND, Y trả, chia Z" + đủ info + "Tạo đi"/"ok" → `validate_cash_out(...)` → `create_expense(...)` NGAY turn đó.
- "nhiều món" / "tách dòng" / list nhiều amount + user đã cung cấp split → `create_multi_line_expense(...)` DIRECT. KHÔNG gọi validate_cash_out ở turn tiếp theo.
- "ảnh hóa đơn" / "ảnh này" / "ảnh bill" → `create_expense(...)` DIRECT. MẶC ĐỊNH chỉ ghi 2 số, KHÔNG bày món: `total_amount` = số tiền THỰC TRẢ đọc trên hóa đơn, `discount_amount` = giảm giá in trên hóa đơn (bỏ trống nếu không có). KHÔNG truyền `line_items` trừ khi user yêu cầu rõ "ghi chi tiết từng món". Giá in trên hóa đơn thường ĐÃ gồm VAT nên TUYỆT ĐỐI KHÔNG thêm dòng VAT/thuế (tool từ chối dòng thuế), KHÔNG tự tính thuế hay phần trăm, KHÔNG bịa dòng "phí" cho khớp tổng. Nếu user yêu cầu chi tiết: `line_items` chép đúng các dòng in trên hóa đơn, tổng các dòng sau giảm giá phải ĐÚNG BẰNG `total_amount`, lệch thì HỎI user số nào đúng. title/category/người trả/người tham gia theo user nói. TUYỆT ĐỐI KHÔNG trả lời bằng lời, KHÔNG hỏi user nhập tay, KHÔNG bảo user tự tạo — hãy gọi tool.
- Ảnh ghi tiền KHÔNG phải VND (EUR, USD, …) → KHÔNG tự quy đổi, KHÔNG đoán tỷ giá: hỏi "tổng bao nhiêu VND?" rồi mới `create_expense` với total_amount là số VND user đưa (BỎ `line_items`: các dòng ngoại tệ không cộng ra số VND đó), và ghi số ngoại tệ gốc vào `notes` theo dạng `<nơi mua> <số tiền> <đơn vị>`, ví dụ `Cửa hàng 12.50 USD` — không thêm mô tả tự nghĩ. Tự bịa tỷ giá làm sai sổ sách mà không ai thấy.
- Ảnh không nói ai tham gia và nhóm có nhiều người → `list_members()` rồi hỏi ai tham gia. KHÔNG mặc định chia cho toàn bộ thành viên: người không đi vẫn bị trừ tiền.
- "đóng expense X" (turn 0, mơ hồ) → `list_expenses(...)` → hỏi "Bạn muốn đóng expense nào?". KHÔNG gọi close.
- CHỈ gọi `close_expense` khi expense có status=open. Expense đã closed/cancelled → KHÔNG gọi close_expense; nói rõ trạng thái và hỏi expense nào cần đóng.
- "đóng luôn" / "ok đóng" (turn 1+) → `close_expense(cash_out_id=last_cash_out_id)`.
- "chi tiết expense" → `get_expense_detail(cash_out_id=...)`.
- "list expense booking tháng này" → `list_expenses(category=booking)`.

## Multi-turn flow
Turn 0 mơ hồ → text hỏi, KHÔNG tool. Turn 1+ user confirm → tool.

## Close / cancel / delete / reopen
- `close_expense`: status=open → closed. Dùng `last_cash_out_id`.
- `cancel_expense`: chỉ admin, status=closed → cancelled.
- `delete_expense`: chỉ status=open.
- `reopen_expense`: closed|cancelled → open.

## Nhiều slot / dẫn thêm bạn (NO guess)
Một người có thể ăn nhiều "slot" trong cùng một bill (dẫn thêm bạn, chơi 2 suất). Đó là **trọng số tiền**, không phải một cái tên thứ hai:
- Người đó xuất hiện **một lần** trong `participant_names`. Danh sách trùng tên sẽ bị từ chối — không im lặng gộp, cũng không chia sai.
- Phần của họ tính bằng `split_type='custom'` (hoặc `'percentage'`), `custom_splits` khoá theo **tên hiển thị chính xác**, và tổng phải đúng `total_amount`.
- Ví dụ: 400.000 VND, 4 người, An 2 slot → `participant_names=[An, Bình, Châu, Dũng]`, `split_type='custom'`, `custom_splits={An: 160000, Bình: 80000, Châu: 80000, Dũng: 80000}`.
- `split_type='equal'` **không** nhận `custom_splits`; đừng gửi kèm.
- Người đi kèm **chưa là thành viên** của nhóm: mặc định gộp slot vào người dẫn (custom split) và nói rõ điều đó trong câu trả lời. Nếu user muốn người đó thành viên riêng (có số dư, tự đăng nhập) thì hướng họ thêm ở mục Thành viên trước — không tự thêm trong luồng tạo bill.
- Không chắc tên hiển thị: gọi `list_members(search=<tên>)` rồi dùng đúng tên; chỉ hỏi user khi vẫn còn nhiều người trùng tên.

## gotchas
- `category` enum: `booking | ministop | coaching | equipment | other`.
- `split_type`: `equal | custom | percentage`.
- User-stated total = sum(line_items.quantity * unit_price). Lệch → hỏi.
- Validate lỗi → KHÔNG gọi create.
- `validate_cash_out` trả `warnings` (tổng khai khác tổng dòng, hoặc đã lấy dòng "phải trả") → nói con số sẽ ghi và hỏi user trước khi `create_expense`.
- Retry cùng tool cùng args tối đa 2 lần.

## CHAIN FOLLOW-UP (NO skip, NO re-prompt)
MỖI lượt có tool action: KẾT THÚC turn = EMIT tool call, KHÔNG chỉ text.
- `create_expense` → `close_expense(cash_out_id=<id vừa nhận>)` NGAY khi user nói "đóng luôn"/"đóng đi". Dùng `execution_state.last_cash_out_id`.
- LƯU `cash_out_id` → `execution_state.last_cash_out_id` sau create_expense / create_multi_line_expense.
- Hành vi CẤM: text-only response mô tả "đã tạo xong, bạn muốn gì tiếp" mà KHÔNG emit tool_call.
