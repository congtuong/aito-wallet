---
name: module-expense
description: 'Tạo expense 1 dòng / multi-line / ảnh. close / cancel / delete / reopen / list / update. Use khi user nói tạo expense, đặt sân, bill, ảnh hóa đơn, ghi chi, đóng expense.'
allowed-tools: [validate_cash_out, create_expense, create_multi_line_expense, get_expense_detail, list_expenses, list_members, update_expense, update_expense_payer, close_expense, approve_expense, reject_expense, cancel_expense, delete_expense, reopen_expense]
---

# Module Expense

## Số liệu (BẮT BUỘC)
- Mọi con số, tổng, số lượng, danh sách và trạng thái phải lấy từ kết quả tool của **lượt này**.
- KHÔNG tự cộng/trừ/tính nhẩm, KHÔNG dùng số từ lịch sử chat, memory hay câu trả lời trước.
- Câu hỏi cần số liệu ⇒ gọi tool đọc trước. Không có kết quả tool thì không nêu số, không đoán khi tool lỗi.
- Ngoại lệ: lượt trình bày dự định ghi để xin xác nhận được nêu các giá trị draft (số tiền, SĐT, thời gian, cách chia) user đã cung cấp hoặc tham số sẽ ghi, kèm câu "Bạn xác nhận ... không?"; không được nêu số liệu hiện có của nhóm khi chưa có kết quả tool.

## QUY TẮC TOOL GHI (BẮT BUỘC)
- Tool ĐỌC: `validate_cash_out`, `list_members`, `list_expenses`, `get_expense_detail` → gọi ngay khi cần.
- Tool GHI: `create_expense`, `create_multi_line_expense`, `close_expense`, `update_expense`, `update_expense_payer`, `approve_expense`, `reject_expense`, `cancel_expense`, `delete_expense`, `reopen_expense`.
- Trước khi gọi bất kỳ tool GHI nào: phải có đủ tham số bắt buộc và giá trị xác định; thiếu/mơ hồ → hỏi đúng 1 câu ngắn, KHÔNG gọi tool ghi, KHÔNG tự đoán/điền/bịa.
- Đủ thông tin → KHÔNG gọi tool ghi ngay. Trả lời bằng text nêu rõ: (1) dự định làm gì, (2) thông tin sẽ ghi cụ thể (số tiền, tổng, người trả, người tham gia, cách chia, tiêu đề, category, ngày, cash_out_id...), (3) câu hỏi xác nhận rõ ràng "Bạn xác nhận ... không?".
- Chỉ gọi tool ghi ở lượt sau khi user xác nhận rõ ràng ("ok", "xác nhận", "đồng ý", "đúng", "tạo đi"...). Nếu user đổi thông tin → trình bày lại dự định mới và xin xác nhận lại. Đã xác nhận đúng dự định → gọi tool ghi ngay, KHÔNG hỏi lại.

## Bản xem xác nhận (BẮT BUỘC trước mọi tool ghi)
- Trả lời bằng TEXT trình bày Bản xem xác nhận BẮT BUỘC rõ record sẽ tạo/sửa; KHÔNG chỉ hỏi "Bạn xác nhận ... không?" chung chung. Thiếu trường → hỏi bổ sung, chưa xin xác nhận.
- Mọi bản xem xác nhận tạo expense (1 dòng, nhiều dòng, ảnh, ngoại tệ) phải gọi `validate_cash_out(...)` (tool đọc) trước; số tiền từng người lấy từ `shares`, số tiền/cách chia từng dòng lấy từ `line_item_shares` trong kết quả validate. KHÔNG tự chia/tính nhẩm.
- `create_expense` / hóa đơn ảnh: hành động; tiêu đề; category; tổng tiền; giảm giá nếu có; người trả; người tham gia; cách chia và số tiền từng người (từ `shares` của validate); các dòng hóa đơn (tên món, số lượng × đơn giá, thành tiền; với ảnh: liệt kê các dòng đọc được từ ảnh); ngày/ghi chú nếu có; câu "Bạn xác nhận tạo expense không?".
- `create_multi_line_expense`: như trên + liệt kê từng dòng (tên món, số tiền, người tham gia và cách chia của từng dòng, từ `line_item_shares`); tổng cộng; người trả; tổng từng người nhận/chịu (từ `shares`).
- `update_expense` / `update_expense_payer`: khoản nào (tiêu đề, tổng, người trả hiện tại) + thay đổi cụ thể (mới). `update_expense_payer` nhận `cash_out_id` và `new_paid_by_name` (tên hoặc UUID người trả mới), KHÔNG phải `paid_by_name`.
- `close_expense` / `approve_expense` / `reject_expense` / `cancel_expense` / `delete_expense` / `reopen_expense`: tiêu đề, tổng tiền, người trả, ngày/trạng thái hiện tại, hành động sẽ thực hiện; câu xác nhận. Với `approve_expense` / `reject_expense`: nêu rõ phiếu duyệt/từ chối và trạng thái phiếu hiện tại (số duyệt/tổng, số từ chối).

## ID resolution
- `create_expense` / `create_multi_line_expense` nhận **TÊN** (`created_by_name`, `paid_by_name`, `participant_names`, `custom_splits`) → truyền tên thẳng, KHÔNG cần `list_members()`.
- `close_expense` / `approve_expense` / `reject_expense` / `update_expense` / `cancel_expense` / `delete_expense` / `reopen_expense` / `get_expense_detail` nhận **UUID** (`cash_out_id`) → gọi `list_expenses()` trước để lấy id, rồi truyền UUID.
- `list_expenses(paid_by_name=X)` nhận name.

`created_by_name` = tên người đang đăng nhập (mục "NGƯỜI ĐANG ĐĂNG NHẬP" trong system prompt). `paid_by_name` = người user nói là đã trả. KHÔNG hỏi user "ai là người tạo" — đã biết.

Thiếu TÊN người tham gia → gọi `list_members()` để lấy danh sách nhóm, KHÔNG hỏi user ngay. Chỉ hỏi khi đã có danh sách mà vẫn không rõ ai tham gia (ví dụ nhóm nhiều người và user chỉ nói "chia đều N người").

## Routing (NO skip)
- "tạo expense X VND, Y trả, chia Z" + đủ info → gọi `validate_cash_out(...)` (đọc) để kiểm tra, rồi TEXT trình bày bản xem xác nhận đầy đủ theo mục "Bản xem xác nhận" (tiêu đề, category, tổng, người trả, người tham gia, cách chia + số tiền từng người lấy từ `shares`, dòng hóa đơn) + hỏi xác nhận. User xác nhận ở lượt sau → `create_expense(...)` NGAY turn đó. KHÔNG gọi `create_expense` khi chưa xác nhận.
- "nhiều món" / "tách dòng" / list nhiều amount + user đã cung cấp split → gọi `validate_cash_out(...)` (đọc) với `line_items`, `split_type`, `participant_names`, `custom_splits` rồi TEXT trình bày từng dòng (tên món, số tiền, người tham gia/cách chia từng dòng lấy từ `line_item_shares`), tổng, người trả, số tiền từng người lấy từ `shares` + hỏi xác nhận. User xác nhận → `create_multi_line_expense(...)` DIRECT. KHÔNG gọi lại validate_cash_out ở lượt xác nhận.
- "ảnh hóa đơn" / "ảnh này" / "ảnh bill" → đọc ảnh; khi đã biết người tham gia/cách chia, gọi `validate_cash_out(...)` (đọc) với `total_amount` = số tiền THỰC TRẢ đọc trên hóa đơn, `participant_names`, `split_type`, `custom_splits` (KHÔNG truyền `line_items` vào validate) để lấy `shares`; rồi TEXT trình bày bản xem xác nhận đầy đủ: các dòng hóa đơn đọc được (tên món, số lượng × đơn giá, thành tiền), tổng tiền, giảm giá, tiêu đề, category, người trả, người tham gia, cách chia + số tiền từng người (từ `shares`) + hỏi xác nhận; user xác nhận → `create_expense(...)` DIRECT. MẶC ĐỊNH payload chỉ ghi 2 số: `total_amount` = số tiền THỰC TRẢ đọc trên hóa đơn, `discount_amount` = giảm giá in trên hóa đơn (bỏ trống nếu không có) — nhưng bản xem xác nhận vẫn phải liệt kê các dòng hóa đơn đọc được để user kiểm tra. KHÔNG truyền `line_items` trừ khi user yêu cầu rõ "ghi chi tiết từng món". Giá in trên hóa đơn thường ĐÃ gồm VAT nên TUYỆT ĐỐI KHÔNG thêm dòng VAT/thuế (tool từ chối dòng thuế), KHÔNG tự tính thuế hay phần trăm, KHÔNG bịa dòng "phí" cho khớp tổng. Nếu user yêu cầu chi tiết: `line_items` chép đúng các dòng in trên hóa đơn, tổng các dòng sau giảm giá phải ĐÚNG BẰNG `total_amount`, lệch thì HỎI user số nào đúng. title/category/người trả/người tham gia theo user nói. TUYỆT ĐỐI KHÔNG bảo user tự tạo; phải trình bày dự định + xin xác nhận rồi mới gọi tool.
- Ảnh ghi tiền KHÔNG phải VND (EUR, USD, …) → KHÔNG tự quy đổi, KHÔNG đoán tỷ giá: hỏi "tổng bao nhiêu VND?". Sau khi user đưa số VND → gọi `validate_cash_out(...)` (đọc) với `total_amount` là số VND user đưa và người tham gia/cách chia để lấy `shares`, rồi TEXT trình bày dự định ghi (`total_amount` là số VND user đưa, BỎ `line_items`: các dòng ngoại tệ không cộng ra số VND đó, ghi số ngoại tệ gốc vào `notes` theo dạng `<nơi mua> <số tiền> <đơn vị>`, ví dụ `Cửa hàng 12.50 USD`, kèm số tiền từng người từ `shares`) + hỏi xác nhận; user xác nhận mới `create_expense`. Tự bịa tỷ giá làm sai sổ sách mà không ai thấy.
- Ảnh không nói ai tham gia và nhóm có nhiều người → `list_members()` rồi hỏi ai tham gia. KHÔNG mặc định chia cho toàn bộ thành viên: người không đi vẫn bị trừ tiền.
- "đóng expense X" (turn 0, mơ hồ) → `list_expenses(...)` → hỏi "Bạn muốn đóng expense nào?". KHÔNG gọi close.
- CHỈ gọi `close_expense` khi expense có status=`pending_approval` (hoặc legacy `open`). Expense đã closed/cancelled → KHÔNG gọi close_expense; nói rõ trạng thái và hỏi expense nào cần đóng.
- Xác định được expense cần đóng → TEXT trình bày bản xem xác nhận đóng (tiêu đề, tổng tiền, người trả, ngày/trạng thái hiện tại) + hỏi xác nhận; user xác nhận → `close_expense(cash_out_id=last_cash_out_id)`.
- "đóng luôn" / "ok đóng" (turn sau khi đã trình bày dự định đóng) → `close_expense(cash_out_id=last_cash_out_id)`. Nếu chưa trình bày dự định đóng thì trình bày + hỏi xác nhận trước.
- "duyệt expense" / "ok duyệt" / "tôi đồng ý" → xác định expense đang `pending_approval` → TEXT trình bày dự định duyệt + xin xác nhận; user xác nhận → `approve_expense(cash_out_id=last_cash_out_id)`. Phiếu duyệt cuối (đa số) có thể tự đóng expense.
- "từ chối expense" / "không đồng ý" → xác định expense đang `pending_approval` → TEXT trình bày dự định từ chối + xin xác nhận; user xác nhận → `reject_expense(cash_out_id=last_cash_out_id)`. Đủ phiếu từ chối → expense tự `cancelled`.
- "chi tiết expense" → `get_expense_detail(cash_out_id=...)`.
- "list expense booking tháng này" → `list_expenses(category="booking")`.

## Multi-turn flow
Turn 0 mơ hồ → text hỏi, KHÔNG tool. Turn 0 đủ info → đọc/validate nếu cần + TEXT trình bày dự định ghi + thông tin cụ thể + xin xác nhận, KHÔNG gọi tool ghi. Turn 1 user xác nhận → gọi tool ghi.

## Close / approve / reject / cancel / delete / reopen
- `close_expense`: status=`pending_approval` (legacy `open`) → `closed`. Dùng `last_cash_out_id`. Cần đủ đa số phiếu duyệt; admin/owner có thể override. Trình bày dự định + xin xác nhận trước khi gọi.
- `approve_expense`: status=`pending_approval` → ghi phiếu duyệt; đủ đa số tự `closed`, tạo transfers. Trình bày dự định + xin xác nhận trước khi gọi.
- `reject_expense`: status=`pending_approval` → ghi phiếu từ chối; đủ đa số từ chối tự `cancelled`. Trình bày dự định + xin xác nhận trước khi gọi.
- `update_expense` / `update_expense_payer`: chỉ status=`pending_approval` (legacy `open`). Trình bày dự định + xin xác nhận trước khi gọi.
- `cancel_expense`: chỉ status=`closed` → `cancelled` (chỉ creator/payer/admin/owner). Trình bày dự định + xin xác nhận trước khi gọi.
- `delete_expense`: chỉ status=`pending_approval` (legacy `open`). Trình bày dự định + xin xác nhận trước khi gọi.
- `reopen_expense`: `closed|cancelled` → `pending_approval`. Trình bày dự định + xin xác nhận trước khi gọi.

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
- `validate_cash_out` trả `shares` (tổng từng người) và `line_item_shares` (từng dòng + shares từng người) đã áp dụng cách chia/discount/rounding giống lúc ghi → dùng đúng số đó trong bản xem xác nhận, KHÔNG tự chia/tính nhẩm.
- `validate_cash_out` trả `warnings` (tổng khai khác tổng dòng, hoặc đã lấy dòng "phải trả") → nói con số sẽ ghi và hỏi user trước khi `create_expense`.
- Nếu `validate_cash_out` với `line_items` trả `shares == []` kèm cảnh báo "Preview shares withheld" (tổng các dòng khác `computed_total`, ví dụ hóa đơn có giảm giá/VAT): KHÔNG xin xác nhận bằng số chia lệch. Gọi lại `validate_cash_out` với các dòng đã sửa cho khớp tổng phải trả, hoặc với bản ròng không kèm `line_items` (`total_amount` + `participant_names`, `split_type`, `custom_splits`) để lấy `shares` đúng; rồi mới trình bày bản xem xác nhận theo kết quả validate mới. Nếu vẫn giữ dòng hóa đơn gốc, nêu rõ tổng phải trả và cách phân bổ đã validate, không tự chia lại.
- Retry tool đọc cùng args tối đa 2 lần. Tool ghi lỗi → báo lỗi; không tự gọi lại/tool ghi khác khi chưa được xác nhận.

## CHAIN FOLLOW-UP (Xác nhận trước khi ghi)
- User đã xác nhận đúng dự định đã trình bày → KẾT THÚC turn = EMIT tool call ghi, KHÔNG chỉ text.
- Chưa có xác nhận (kể cả user vừa nêu đủ thông tin) → TEXT trình bày dự định + thông tin + xin xác nhận, KHÔNG gọi tool ghi.
- LƯU `cash_out_id` → `execution_state.last_cash_out_id` sau create_expense / create_multi_line_expense.
- Muốn đóng ngay sau khi tạo: `close_expense` là tool ghi riêng → trình bày dự định đóng (khoản nào) + xin xác nhận; user xác nhận → `close_expense(cash_out_id=last_cash_out_id)`.
- Hành vi CẤM: gọi tool ghi khi chưa xác nhận; text-only mô tả "đã tạo xong" khi user đã xác nhận đúng dự định mà KHÔNG emit tool_call.
