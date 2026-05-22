import { Dictionary } from "../../types";

export const transfer: Dictionary = {
  'transfer.qr.generating': 'Đang tạo mã VietQR bảo mật...',
  'transfer.qr.scanToPay': 'Quét để thanh toán',
  'transfer.qr.transferAmount': 'Chuyển {{amount}} cho {{name}}',
  'transfer.qr.missing': 'Thiếu dữ liệu QR',
  'transfer.qr.sendRequest': 'Gửi yêu cầu xác nhận',
  'transfer.qr.requestSent': 'Đã gửi yêu cầu xác nhận',
  'transfer.qr.footer': 'Người nhận sẽ được thông báo để xác minh thanh toán của bạn.',
  'transfer.qr.toast.generateFailed': 'Không thể tạo mã QR',
  'transfer.qr.toast.bankNotConfigured': 'Người nhận chưa cấu hình thông tin ngân hàng. Hãy nhờ họ cập nhật trong phần Hồ sơ.',
  'transfer.qr.toast.settlementGenerateFailed': 'Không thể tạo mã QR ngân hàng cho khoản tất toán này',
  'transfer.qr.toast.requestSent': 'Đã gửi yêu cầu xác nhận cho {{name}}',
  'transfer.qr.toast.requestFailed': 'Không thể gửi yêu cầu xác nhận',
};
