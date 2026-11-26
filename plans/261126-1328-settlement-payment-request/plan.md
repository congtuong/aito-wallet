# Yêu cầu trả tiền: gửi QR tất toán qua email

## Mục tiêu

Từ members UI: tạo full settlement (đã có) **rồi gửi email kèm QR** cho người phải trả. Hiện chỉ có bước tạo QR.

## Hiện trạng (đã đọc code)

| Thành phần | Hành vi hiện tại |
|---|---|
| `POST /api/tenants/{id}/settlements` (`services/debt_calculation/routes.py:151`) | Tạo/lấy batch + `generate_qr`. Trả `SettlementQrResponse{qr_payload, transfer_content, bank_details}`. Không gửi gì. |
| `get_or_create_batch` → `_notify_batch_created` (`services/settlements/batches.py:273`) | Chỉ báo **creditor** (`settlement_created`) để họ bấm xác nhận đã nhận tiền. Người trả không nhận gì. |
| `SettlementQrModal` (`components/transactions/SettlementQrModal.tsx`) | Tạo QR + footer xác nhận (creditor/debtor). Không có nút gửi. |
| Email QR | Đã có sẵn: `EmailDispatcher._qr_png` + `QR_CID` + `_email_qr_pieces` (dispatchers.py:561, 816). Được dùng bởi `cash_out_closed`. |
| Outbox | `NotificationOutbox.enqueue` ghi row + `delivery_status`; worker Arq gửi async, có retry/dead-letter. |
| Người nhận email | `EmailDispatcher` bắt buộc `member.user_id` + `User.email`. Ghost (`user_id IS NULL`) chỉ có đúng 1 entry `in_app` — quy định tại `docs/domain/notifications.md:10–12`, không phải giới hạn kỹ thuật. |
| `TenantMember.email` | Có trong model, đã canonical hoá, nhưng **không** dùng cho notification. `MemberResponse.email` fallback sang `User.email` (`services/members/members.py:255`). |

## Thiết kế

### 1. Notification type mới

`settlement_payment_requested` — gửi cho **debtor** (`batch.from_member_id`), không phải creditor.

- Không đăng ký trong `ACTION_SPECS` (debtor không confirm; creditor confirm qua type cũ).
- Thêm vào `actions/specs.py`:
  - `_LINKS`: `("/t/{tenant}/finance?tab=settle", "/t/{tenant}/share/settle")`
  - `_CTA_LABELS`: `"Mở CourtPay để thanh toán"`
  - `_AMOUNT_LABELS`: `"Số tiền cần trả"`
  - `_COUNTERPARTY_LABELS`: `"Người nhận tiền"`
- Thêm `_NOTE_BUILDERS`: nhắc QR đính kèm (nếu có), đây là yêu cầu thanh toán từ <creditor>, đã trả rồi thì bỏ qua/đối chiếu.
- metadata: `batch_id, amount, share_amount, total_amount, transfer_count, transfer_content, qr_payload, bank_details, counterparty, from_name`.
  - `share_amount` + `amount` để `NotificationSettlementCard` (in-app) hiện số tiền + QR.
- Channels: `("in_app", "email", "telegram")` — tuỳ preference/khả dụng.

### 2. Endpoint

```
POST /api/tenants/{tenant_id}/settlements/{batch_id}/request-payment
```

Quyền: `is_staff(role)` **hoặc** `current_member.id == batch.to_member_id` (creditor được tự gửi QR cho người nợ — cùng quyền với việc tạo QR ở route hiện tại). Bắt buộc `current_member.tenant_id == tenant_id`, chưa archived.

Lỗi có mã rõ:
- `404` batch không thuộc tenant.
- `400` `batch_not_pending` / `nothing_to_pay`.
- `400` `no_bank_details` — `generate_qr` trả `(None, None)`; UI phải hướng dẫn cấu hình bank.
- `503` `email_not_configured` (SMTP tắt).
- `400` `email_not_deliverable` với `reason`: `no_account` (ghost), `no_email`, `opted_out` (`notify_email=false`). Không có nhánh nào bỏ qua preference.
- `429` `payment_request_too_soon` — chống spam: 1 lần / batch / 5 phút (query `Notification` gần nhất type + `member_id` + `batch_id`).

Response: `{ queued: true, email: "<địa chỉ>", remaining_amount, transfer_count }`.

Mở rộng `SettlementQrResponse` thêm `debtor_email: str | None` — **email giao được** (`has_user && notify_email && email_available`), không phải `TenantMember.email`; trả trong cả create/get để modal bật/tắt nút trước khi bấm. Ghost hoặc người tắt email → `null`.

Service: `SettlementService.request_payment(batch_id, tenant_id, actor)` trong `batches.py`:
1. load batch + `from_member`, `to_member`; assert pending/remaining.
2. `qr_payload, bank_details = await self.generate_qr(batch)`; fail nếu thiếu bank.
3. `transfer_content = settlement_content(batch.id)`.
4. `prefs = await load_member_preferences(self.session, batch.from_member_id)`; nếu `not (prefs.has_user and prefs.email and prefs.email_available)` → raise domain error map sang `400 email_not_deliverable` (reason `no_account`/`no_email`/`opted_out`) **trước khi** enqueue.
5. `NotificationOutbox(self.session).enqueue(...)`.
6. trả `(notification, prefs.email_address)`.

### 3. Ghost: giữ nguyên policy

`docs/domain/notifications.md:10–12`: ghost nhận **đúng một** entry `in_app`; Telegram/email chỉ thêm khi member bật kênh và transport tiếp cận được. Không sửa `load_member_preferences`, `effective_channels`, `ExternalMemberDispatcher` hay thêm cờ `force_email` — mọi thay đổi như vậy sẽ khiến event/cash-out tự động gửi email cho ghost, trái với policy và trái với cam kết "chỉ gửi khi con người bấm".

Hệ quả cho endpoint:

1. Sau khi có batch, gọi `load_member_preferences(session, batch.from_member_id)`.
2. Email chỉ khả dụng khi `preferences.has_user and preferences.email and preferences.email_available` (SMTP bật + `User.email`). Nếu không → `400 email_not_deliverable` với `reason` tương ứng; **không** enqueue row, **không** tạo email entry rỗng.
3. `enqueue(channels=("in_app","email","telegram"))` vẫn để `effective_channels` là nguồn quyết định cuối; test xác nhận `notify_email=false` → `delivery_status` không có `email`.
4. `debtor_email` trong `SettlementQrResponse` = email **giao được** (chỉ khi đủ 3 điều kiện trên), không phải `TenantMember.email`. Ghost có `member.email` vẫn trả `null` — UI hiển thị "thành viên chưa có tài khoản nhận email" và hướng dẫn dùng QR tại chỗ/chia sẻ link.
5. Ghost vẫn nhận thông báo `in_app` khi batch được tạo? Không thêm trong phase này: hiện `get_or_create_batch` chỉ báo creditor; thêm báo debtor in-app là thay đổi hành vi riêng, cần quyết định độc lập.

### 4. Frontend

- `settlementApi.requestPayment(tenantId, batchId)`; type `debtor_email`.
- `SettlementQrModal`: prop `canRequestPayment?: boolean`.
  - Component mới `parts/SettlementRequestEmailAction.tsx` (Mail icon):
    - đang tải / đang gửi / `debtor_email == null` → disabled; caption theo lý do backend trả (`no_account` → "Thành viên chưa có tài khoản nhận email"; `opted_out` → "Thành viên đã tắt nhận email"; `no_email` → "Tài khoản chưa có email").
    - thành công → toast `Đã xếp hàng gửi QR tới {{email}}` (outbox async: không hứa "đã nhận").
    - lỗi: 429 → "Vừa gửi gần đây, thử lại sau"; 400 `no_bank_details` → "Người nhận chưa cấu hình ngân hàng"; 503 → "Email chưa được bật trên hệ thống".
  - Chỉ hiện khi batch còn pending và chưa paid; không đổi footer confirm hiện có.
- Wiring `canRequestPayment`:
  - `app/(app)/t/[tenantId]/members/page.tsx`: `isAdmin || currentMember?.id === selectedDebtPair.to_member_id`.
  - `components/finance/parts/SettleSettlementDialog.tsx`: cùng quy tắc.
  - `components/members/parts/MemberOpenDebtList.tsx` (member detail → overview, group "owe"): nút "Yêu cầu trả tiền" mở `SettlementQrModal` với `fromMemberId=member.id, toMemberId=counterpartyId`, `canRequestPayment = isStaff`. Cần role hiện tại → hook nhỏ `useCurrentMember(tenantId)` dùng `memberApi.me` (page detail chưa có).
  - Portal member (`PortalFinance`): phase sau; creditor-side chỉ có ở admin/finance nên chưa cần cho yêu cầu này.
- i18n `lib/i18n/locales/{vi,en}/settlement.ts`: `settlement.request.*`.

## Phases

1. **Backend contract** — schema `debtor_email`, service `request_payment`, route, notification type + copy maps. Không đổi preferences/dispatchers.
2. **Frontend action** — API + types + modal email action + i18n; wire members page & finance dialog.
3. **Member detail entry** — `useCurrentMember`, nút per owe-group trong `MemberOpenDebtList`.
4. **Verification** — tests + manual SMTP capture.

## Tests

Backend (`tests/test_settlements.py`, `tests/test_notification_dispatchers.py`):
- creditor gọi được; staff gọi được; member khác `403`; cross-tenant `404`.
- batch paid/cancelled → `400`; remaining 0 → `400`.
- debtor không có tài khoản (ghost) → `400 email_not_deliverable reason=no_account`; không tạo Notification row.
- debtor có user nhưng `notify_email=false` → `400 reason=opted_out`; nếu vẫn enqueue (nhánh khác) thì `delivery_status` **không** có `email`.
- SMTP tắt → `503 email_not_configured`.
- notification tạo đúng 1 row cho **debtor**, metadata có `qr_payload`/`bank_details`/`transfer_content`/`batch_id`; `delivery_status.email = pending`.
- gọi 2 lần trong 5 phút → `429`.
- email render: HTML chứa `cid:courtpay-payment-qr`, có part `image/png`; plain text có ghi chú QR.
- ghost có `TenantMember.email` → decode `SettlementQrResponse.debtor_email is None`, và không có email channel.
- regression: `test_cash_outs_dispatch.py` (QR email cũ vẫn chạy) + `test_notification_dispatchers.py` (ghost vẫn chỉ `in_app`).

Frontend (`SettlementQrModal.test.tsx`):
- nút hiện khi `canRequestPayment`; ẩn khi false.
- `debtor_email=null` → disabled + hint theo reason, không gọi API.
- `debtor_email` có giá trị → enabled; bấm → POST đúng `batch.id`; toast thành công; lỗi 429 hiện thông báo.

## Verification commands

```bash
cd backend && uv run pytest tests/test_settlements.py tests/test_notification_dispatchers.py tests/test_cash_outs_dispatch.py -q
cd frontend && bun test components/transactions/SettlementQrModal.test.tsx components/members/__tests__ && bunx tsc --noEmit && bun run lint && bun run build
```

Manual: chạy SMTP debug cục bộ (`aiosmtpd` port 1025, `EMAIL_ENABLED=true`), dùng member đã có tài khoản + `notify_email=true`, tạo settlement từ members page, bấm gửi, xác nhận email có ảnh QR inline + đúng số tiền/nội dung, và notification in-app hiện QR. Kiểm tra thêm một ghost: nút bị disable kèm lý do `no_account`.

## Risks

- **Async**: response chỉ là "đã xếp hàng"; worker có thể fail/dead-letter. UI copy phải nói rõ; log `delivery_status` để tra.
- **Ghost/opted-out**: policy giữ nguyên nên một phần thành viên không nhận được email. UI phải nói rõ lý do và vẫn cho dùng QR tại chỗ/chia sẻ link; không được giả vờ "đã gửi".
- **Bank thiếu**: không có QR hợp lệ → phải chặn ở backend, không gửi email rỗng.
- **Spam nội bộ**: dedupe theo batch; không tự động gửi khi tạo batch (tránh mỗi lần mở modal lại email).
- **PII**: `debtor_email` chỉ trả cho participant của batch (staff/creditor/debtor), không lộ qua tenant scope khác.
