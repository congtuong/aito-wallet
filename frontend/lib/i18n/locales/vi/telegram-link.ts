// /t/[tenantId]/telegram-link — trang sau đăng ký gợi ý liên kết
// Telegram trước khi vào dashboard. Tái sử dụng component
// LinkTelegramStep; trang này chỉ giữ eyebrow/heading/body và điều
// hướng skip/done.
import { Dictionary } from "../../types";

export const telegramLink: Dictionary = {
  "telegramLink.eyebrow": "Bước cuối",
  "telegramLink.heading": "Liên kết Telegram",
  "telegramLink.body":
    "Liên kết Telegram để ghi nhận thanh toán, nhận nhắc sự kiện và chat với nhóm. Bạn có thể làm sau trong Cài đặt.",
  "telegramLink.done": "Mở dashboard",
};
