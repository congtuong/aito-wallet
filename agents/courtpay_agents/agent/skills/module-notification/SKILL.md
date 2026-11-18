---
name: module-notification
description: 'Hộp thư CourtPay — đọc và đánh dấu thông báo, giải thích kênh in-app/Telegram/email và link hành động trong thông báo. Use khi user nói thông báo, notification, hộp thư, email, chuông, đã đọc.'
allowed-tools: [list_notifications, mark_notification_read, mark_all_notifications_read]
---

# Module Notification

## Kênh gửi
- Mỗi thông báo là một row `notifications`; **in-app luôn có**.
- Telegram/email chỉ được enqueue khi user bật preference **và** transport dùng được
  (Telegram có private link + bot token; email có địa chỉ + SMTP bật).
- Ghost (member chưa có account) chỉ có in-app và chỉ thấy trong portal share link.
- Email/Telegram không gửi ngay lúc tạo: worker nền (ARQ cron) mới dispatch.
  Thấy row trong DB **không** đồng nghĩa đã gửi xong.

## Routing (NO skip)
- "có thông báo gì" / "hộp thư" / "chưa đọc" → `list_notifications(unread_only=True|False)`.
- "đánh dấu đã đọc <id>" → `mark_notification_read(notification_id=...)`.
- "đọc hết" / "đánh dấu tất cả" → `mark_all_notifications_read()`.
- "email của tôi có gì" / "sao không nhận được mail" → trả lời bằng kiến thức kênh ở trên,
  KHÔNG hứa gửi lại: agent không có tool gửi thông báo hay ép worker chạy.

## Nội dung thông báo
- `notif_metadata.links` chứa `app` (quản trị) và `share` (portal). Mở đúng link đó khi user hỏi "xem ở đâu".
- Event: `event_created` / `event_reminder` có thể kèm `actions` join/decline trong app
  và nút **Tham gia / Từ chối** trong email/Telegram. Link `/act/<token>` chỉ dùng một lần,
  hết hạn sau 30 ngày, và bị từ chối nếu nội dung sự kiện đã đổi.
- Sự kiện đã đóng điểm danh thì thông báo nhắc chỉ còn link "xem chi tiết", không có nút RSVP.
- Số tiền/QR/ngân hàng chỉ xuất hiện ở thông báo có metadata tiền (`cash_out_closed`, ...).
- Thông báo event **không phải** yêu cầu thanh toán; đừng nói user cần trả tiền.

## gotchas
- Trả lời bằng tiêu đề + loại + link liên quan; UUID chỉ dùng khi user hỏi ID hoặc để gọi tool.
- `type` filter của `list_notifications` là tên kỹ thuật (`event_created`, `cash_out_approval`...).
- Retry cùng tool cùng args tối đa 2 lần.
