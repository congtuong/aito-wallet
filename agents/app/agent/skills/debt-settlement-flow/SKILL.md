---
name: debt-settlement-flow
description: Toàn bộ luồng công nợ — khám phá, tạo batch, QR, xác nhận, bao gồm cả trả góp/trả thừa/tất toán ròng. Dùng khi user nhắc tới nợ, trả, chuyển khoản, QR.
---

# Debt & Settlement Flow — Luồng Công Nợ

Bao gồm 5 sub-workflow trong 1 skill: discover, batch+QR, confirm, partial/over handling, net settlement.

## User Profile (liên kết với conductor)

Áp dụng `last_used_bank_config_id` từ profile khi user nói "QR tất toán" / "QR cho Alice" mà không chỉ định bank. Nếu profile trống → hỏi bank trước.

Áp `qr_compact_mode` khi render ảnh QR cho user.

**Workflow / trajectory awareness**: nếu profile có note `kind=workflow` hoặc `kind=pattern` (trajectory) khớp với intent hiện tại (vd: "tất toán cho Alice"), ưu tiên theo `workflow_steps` đã học. Trajectory notes có `success_count` cao = chuỗi đã chạy ổn nhiều lần, tin tưởng cao.

Counters + bank-config + auto-settle KHÔNG bị bump bởi sub-skill này. Reflection hook tự ghi `last_used_bank_config_id` khi `generate_bank_transfer_qr` / `settle_all_debts` / `confirm_settlement` thành công, và cập nhật `auto_settle_samples/accepts` từ reply signal sau `close_expense`.

## Khi nào dùng

User nói: "ai nợ ai", "trả nợ", "QR", "tất toán", "đã chuyển rồi", "duyệt thanh toán", "tổng nợ", "còn nợ bao nhiêu".

## Trạng thái transfer (5 trạng thái)

```text
pending          → mới tạo, chưa ai chuyển
progressing      → payer báo "đã chuyển", chờ receiver xác nhận
partially_paid   → đã trả 1 phần, còn nợ remaining_amount = amount - paid_amount
completed        → paid_amount = amount
cancelled / rejected
```

**`partially_paid` VẪN LÀ NỢ.** Mọi flow gộp / QR / balance PHẢI tính theo `remaining_amount`, KHÔNG theo `amount`. Khi hiển thị "còn nợ" cho user, LUÔN dùng `remaining_amount`.

## Công cụ dùng chung

| Tool | Mục đích |
|---|---|
| `get_debts` / `get_simplified_debts` | Công nợ ròng theo cặp (đã gộp remaining của partially_paid) |
| `get_debt_pairs` | Công nợ gộp theo chủ nợ (đã gộp remaining) |
| `list_transfers` | Tra cứu transfer cụ thể, lọc theo `status` (pending / progressing / partially_paid / completed) |
| `get_debt_summary` | Tổng quan: số transfer mỗi loại, tổng remaining |
| `get_balance` | Số dư 1 member: topup_credit + received_remaining - sent_remaining |
| `list_settlements` | Liệt kê batch, lọc theo status |
| `cancel_settlement` | Hủy batch pending |

## Sub-workflow A — Discover (xem ai nợ ai)

### Bước 1: khám phá
- `get_debt_pairs()` → user này nợ ai bao nhiêu (tổng theo `remaining_amount`)
- `get_debts()` / `get_simplified_debts()` → ròng từng cặp
- `get_debt_summary()` → tổng quan toàn nhóm

### Bước 2: present
- Dùng tên member, KHÔNG hiển thị UUID
- Nếu `balance < 0` → "Bob nợ X VND" (còn nợ)
- Nếu `balance > 0` → "Bob có credit X VND" (đã trả thừa trước đó)
- Nếu có transfer `partially_paid` → nói rõ: "Bob còn nợ X (trong tổng Y, đã trả Y-X)"

## Sub-workflow B — Batch + QR (flow gộp, ưu tiên cao nhất)

**Khi nào**: nhiều transfer tới cùng 1 người nhận, hoặc user nói "tất toán", "trả hết", "thanh toán toàn bộ".

```
get_debt_pairs()
settle_all_debts(to_member_identifier="Alice")
send_bank_qr(...)            # nếu capability có
[user pays]
confirm_settlement(batch_id="<UUID>")
```

### `settle_all_debts` tự động:
- Tìm TẤT CẢ transfer còn nợ giữa 2 người (pending + progressing + partially_paid)
- Tính tổng theo `remaining_amount`
- Tạo batch + VietQR cho đúng tổng đó
- Idempotent: nếu batch pending cùng tập transfer thì trả về batch cũ

### Response `settle_all_debts.data`:
- `batch_id`, `total_amount` (remaining), `transfer_count`
- `qr_payload` (đã encode remaining), `transfer_content` (prefix `STL`)
- `bank_bin`, `bank_account_number`, `bank_account_name`, `bank_name`

### Nếu user đã chuyển tiền sau khi QR gộp đã gửi:
- KHÔNG tạo batch mới
- `list_settlements(status="pending")` → tìm batch → `confirm_settlement(batch_id)`

## Sub-workflow C — Single-transfer QR

**Khi nào**: user muốn thanh toán đúng 1 transfer.

```
list_transfers(status="pending", from_name="Bob", to_name="Alice")
# hoặc
list_transfers(status="partially_paid", from_name="Bob", to_name="Alice")
generate_bank_transfer_qr(transfer_id="<UUID>")
send_bank_qr(...)
request_payment_review(payment_id="<UUID>")
approve_payment_review(payment_id="<UUID>")
```

### `generate_bank_transfer_qr`:
- Cho `pending` / `progressing` → QR encode `amount`
- Cho `partially_paid` → QR encode `remaining_amount` (KHÔNG encode `amount` gốc)
- Response có cả `amount`, `paid_amount`, `remaining_amount`, `status`
- Nếu `paid_amount == amount` → lỗi "no remaining amount", không tạo QR

### `request_payment_review`:
- `pending` → `progressing` (chỉ payer hoặc admin)

### `approve_payment_review`:
- `progressing` → `completed`, set `paid_amount = amount`

## Sub-workflow D — Partial / Over handling

### Underpayment (trả thiếu)
Khi `apply_payment` nhận số tiền nhỏ hơn batch total:
- Áp FIFO trên các transfer của batch
- Transfer cuối nhận phần còn lại → chuyển `partially_paid` với `paid_amount` đúng phần đã trả
- Batch KHÔNG bị huỷ; vẫn nợ phần còn lại
- Nói với user: "Bạn đã trả X / tổng Y VND, còn nợ Y-X VND ở khoản [mô tả]"

### Overpayment (trả thừa)
Khi `apply_payment` lớn hơn batch total:
- Phần dư tạo 1 transfer top-up `completed` (from_member_id = null, to_member_id = payer)
- Payer nhận credit, dùng để trừ vào khoản chi sau
- Nói với user: "Bạn đã trả thừa X VND, số dư credit tăng X VND"

### Cash payment (tiền mặt)
- Cả 2 bên phải xác nhận: payer `request_payment_review` → receiver `approve_payment_review`
- Không cần QR

## Sub-workflow E — Net settlement (tất toán ròng)

`bulk_create_net_settlements(scope="self"|"tenant")`:
- Tính net cho từng cặp (trừ qua lại, kể cả partially_paid)
- Với mỗi cặp có net > 0:
  - Đánh dấu TẤT CẢ transfer gốc (pending / progressing / partially_paid) → `completed` + `paid_amount = amount`
  - Tạo 1 transfer tổng hợp mới (`source="net_settlement"`, amount = net)
  - Tạo batch liên kết transfer tổng hợp, sinh QR

`scope="tenant"` chỉ admin/owner.

## Bàn giao về conductor

Sau khi `confirm_settlement` hoặc `bulk_create_net_settlements` xong → set `last_batch_id` mang theo. Nếu user hỏi tiếp "xem số dư" → conductor sẽ route pha 3 (member-operations) với `last_batch_id` để gợi ý `get_balance`.

## Quy tắc cứng

- **KHÔNG hiển thị raw EMV payload** cho user — chỉ gửi qua `send_bank_qr` hoặc render ảnh QR
- **KHÔNG duyệt/xác nhận** khi chưa có tín hiệu rõ ràng tiền đã gửi/đã nhận
- **KHÔNG tự tạo URL QR** từ bên thứ ba — chỉ dùng payload từ tool backend
- **Khi tổng kết**, LUÔN dùng `remaining_amount` (không dùng `amount`) cho cả pending/progressing/partially_paid
- **Khi batch chứa partially_paid**, nói rõ "đã đóng X khoản, trong đó Y khoản đã trả một phần trước đó"
- **Nếu `success=false`**, dừng ngay, nói ngắn gọn thông báo từ backend
- **Nếu transfer đã fully paid (paid_amount = amount)**, không tạo QR mới — báo user
- **Ngôn ngữ**: tiếng Việt có dấu cho giao tiếp, tên trường tiếng Anh khi gọi tool
