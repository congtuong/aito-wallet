import { Dictionary } from "../../types";

export const dashboard: Dictionary = {
  'dashboard.welcome': 'Chào mừng quay lại với {{group}}!',
  'dashboard.titleFallback': 'Bảng điều khiển nhóm',
  'dashboard.greeting': 'Chào {{name}}',
  'dashboard.heroSubtitle': 'Đây là bức tranh tài chính của bạn.',
  'dashboard.shareGroup': 'Chia sẻ nhóm',
  'dashboard.shareCopied': 'Đã sao chép liên kết chia sẻ nhóm!',
  'dashboard.shareMissing': 'Nhóm chưa có mã chia sẻ. Vui lòng tạo trong Cài đặt.',
  'dashboard.shareFailed': 'Không thể sao chép liên kết. Vui lòng thử lại.',
  'dashboard.actions.splitExpense': 'Tách khoản chi',
  'dashboard.actions.instantRecording': 'Ghi nhận tức thì',
  'dashboard.actions.recordTopup': 'Ghi nhận nạp tiền',
  'dashboard.actions.paymentReceived': 'Đã nhận thanh toán',
  'dashboard.actions.addMember': 'Thêm thành viên',
  'dashboard.actions.newMember': 'Thành viên mới/ghost',
  'dashboard.actions.settings': 'Cài đặt',
  'dashboard.actions.manageGroup': 'Quản lý nhóm',
  'dashboard.actions.sendP2P': 'Chuyển P2P',
  'dashboard.actions.directTransfer': 'Chuyển trực tiếp',
  'dashboard.actions.createEvent': 'Tạo sự kiện',
  'dashboard.actions.collectRsvps': 'Lên kế hoạch + nhận RSVP',

  // My Position
  'dashboard.myPosition.title': 'Vị thế của bạn',
  'dashboard.myPosition.youOwe': 'Bạn đang nợ',
  'dashboard.myPosition.youAreOwed': 'Bạn được nhận',
  'dashboard.myPosition.allSettled': 'Bạn đã cân bằng.',
  'dashboard.myPosition.settleCta': 'Tất toán',
  'dashboard.myPosition.toReceive': 'Còn được nhận {{amount}}',
  'dashboard.myPosition.toPay': 'Còn phải trả {{amount}}',
  'dashboard.myPosition.tooltip': 'Bao gồm mọi khoản chi, thanh toán và chuyển khoản liên quan đến bạn.',

  // This Month
  'dashboard.month.inflow': 'Thu tháng này',
  'dashboard.month.outflow': 'Chi tháng này',
  'dashboard.month.net': 'Dòng tiền ròng',
  'dashboard.month.members': 'Thành viên',
  'dashboard.month.helperInflow': 'Tổng thanh toán + tín dụng',
  'dashboard.month.helperOutflow': 'Tổng khoản chi',
  'dashboard.month.helperNet': 'Thu trừ chi',
  'dashboard.month.helperMembers': 'Thành viên đang hoạt động',

  // Action Queue
  'dashboard.queue.title': 'Dành cho bạn',
  'dashboard.queue.empty': 'Hiện không có mục nào cần xử lý.',
  'dashboard.queue.pendingSettlement': '{{count}} khoản chờ tất toán',
  'dashboard.queue.pendingSettlement_other': '{{count}} khoản chờ tất toán',
  'dashboard.queue.pendingTransfers': '{{count}} chuyển khoản chờ bạn xác nhận',
  'dashboard.queue.pendingTransfers_other': '{{count}} chuyển khoản chờ bạn xác nhận',
  'dashboard.queue.upcomingRecurring': '{{count}} khoản định kỳ sắp tới',
  'dashboard.queue.settleCta': 'Xem',
  'dashboard.queue.viewCta': 'Mở',

  // Recent Activity
  'dashboard.recent.title': 'Hoạt động gần đây',
  'dashboard.recent.seeAll': 'Xem tất cả',
  'dashboard.recent.empty': 'Chưa có hoạt động gần đây.',

  // Charts
  'dashboard.charts.debtByMember': 'Dư nợ theo thành viên',
  'dashboard.charts.debtByMemberHelp': 'Ai đang nợ nhiều nhất',
  'dashboard.charts.noDebt': 'Không có dư nợ — mọi người đã cân bằng.',
  'dashboard.charts.debtDaily': 'Biến động nợ theo ngày',
  'dashboard.charts.debtDailyHelp': '{{days}} ngày gần nhất',
  'dashboard.charts.owed': 'Phát sinh',
  'dashboard.charts.settled': 'Đã tất toán',
  'dashboard.charts.noActivity': 'Chưa có hoạt động trong 30 ngày qua.',
};
