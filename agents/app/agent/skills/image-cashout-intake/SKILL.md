---
name: image-cashout-intake
description: Parse receipt images into draft cash-out data, ask clarifications, validate, create cash-out, then remind to close for debt settlement.
---

# Image Cash-Out Intake Skill

Use this skill when the user sends an image (receipt, invoice, transfer slip, handwritten note) and wants to record a cash-out.

## Trigger Examples
- "Tạo khoản chi từ ảnh này"
- "Đây là hóa đơn sân hôm nay"
- "Ghi giúp chi phí trong ảnh"

## Mandatory Flow

### 1) Read image + caption into a draft (no mutation)
- Extract what is visible from image first: title/description, total amount, potential category, possible payer, line items.
- If the receipt shows `subtotal` / `tạm tính`, `discount` / `giảm giá`, VAT, service fee, rounding, or a final payable row (`phải trả`, `thanh toán`, `total`, `grand total`), prefer the final payable amount after all adjustments.
- Do NOT treat raw line-item subtotal as the real expense amount when the receipt clearly shows a lower final payable amount after discount.
- Use caption as extra context only. Do not assume caption is always correct.
- If image is blurry or data is conflicting (image vs caption), raise it to user immediately.

### 2) Clarify required fields before creating cash-out
You MUST ask follow-up questions when any critical field is missing/ambiguous:
- `paid_by_name`
- `participant_names` (especially when caption does not provide members)
- `total_amount` or line totals
- split logic (`equal` / `custom` / `percentage`) when not inferable

Lưu ý: nếu chưa rõ danh sách thành viên tham gia khoản chi, phải hỏi lại trước khi tạo.

When asking, keep questions short and specific. Do not mutate data yet.

### 3) Validate first
After user confirms/clarifies, call `validate_cash_out` with normalized draft.

If validation returns missing members or errors:
- Explain the exact issue clearly.
- Ask user to correct data or confirm member creation flow.
- Do not call create tool until validation is clean.

### 4) Create cash-out
- Single-line receipt: `create_expense`.
- If the receipt has receipt-level discount/fees and the final payable amount differs from the raw line-item subtotal, prefer `create_expense` with the final payable amount.
- Use `create_multi_line_expense` only when the extracted line items already represent the net payable amounts correctly, or when different participants/splits per line are truly required and unambiguous.

Always confirm the created result from returned envelope (`success`, `data.cash_out_id`, `status`).

### 5) Post-create reminder (required)
After successful create, remind user the cash-out is OPEN and must be closed to start debt settlement:
- Ask: "Bạn muốn mình đóng khoản chi này ngay bây giờ không?"
- Explain briefly: call `close_expense(cash_out_id=...)` to trigger transfer creation and settlement flow.

## Response Style
- Keep extraction summaries and follow-up questions very short.
- Preserve the careful intake tone, but do not restate obvious details.

## Guardrails
- Never invent member names not confirmed by user.
- Never hide extraction uncertainty; surface it explicitly.
- Always show amount in VND integer format.
- Prefer member names, never UUIDs in user-facing replies.
