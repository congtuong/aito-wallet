// Flat share-surface copy. Keys are dotted so `t("share.pin.heading")` looks
// up directly in the message dictionary (`MESSAGES[key]`) instead of relying
// on nested-object access. All other locales (members, auth, common) use the
// same flat-key shape, so this matches the existing convention — required
// because `Dictionary = Record<string, string>` only accepts flat keys.
export const share: Record<string, string> = {
  'share.eyebrow': 'Lời mời',
  'share.heading': 'Tham gia nhóm',
  'share.body': 'Tạo tài khoản và tham gia nhóm. Số điện thoại của bạn là thứ liên kết số dư và lịch sử của bạn vào tài khoản.',
  'share.cta': 'Tham gia nhóm',
  'share.legal': 'Khi tham gia, bạn chấp nhận các giao dịch chi tiêu và chuyển khoản của nhóm.',
  'share.badmintonManagement': 'Quản lý cầu lông',
  'share.title': 'CourtPay',
  'share.subtitle': 'Theo dõi sân, cầu và số dư cùng nhóm của bạn.',
  'share.tenantFallback': 'Nhóm cầu lông',
  'share.missingLink': 'Liên kết mời đã hết hạn',
  'share.missingLinkDesc': 'Nhờ người gửi lại liên kết cho bạn.',
  'share.missingLinkCta': 'Về trang chủ',
  'share.openPin': 'Đăng nhập bằng PIN',
  // Người đã có tài khoản: đường đăng nhập bằng mã PIN cần một mã PIN
  // mà họ có thể chưa có, và đăng ký lại thì không được.
  'share.openLogin': 'Đã có tài khoản? Đăng nhập',
  // Nhóm có mã PIN mời sẽ yêu cầu mã đó trước khi cho vào.
  'share.pin.groupPinLabel': 'Mã PIN mời của nhóm',
  'share.joined': 'Bạn đã vào nhóm',
  'share.joinFailed': 'Không thêm được bạn vào nhóm. Hãy thử lại.',
  'share.ctaOpen': 'Mở bảng điều khiển',
  'share.savedOnDevice': 'Đã lưu trên thiết bị — không cần giữ liên kết.',
  'share.pin.eyebrow': 'Đăng nhập',
  'share.pin.heading': 'Nhập số điện thoại và PIN',
  'share.pin.body': 'Dùng số điện thoại bạn đã đưa cho quản trị viên nhóm và mã PIN 6 số của bạn. Áp dụng cho cả thành viên khách và thành viên đã có tài khoản.',
  'share.pin.phoneLabel': 'Số điện thoại',
  'share.pin.phonePlaceholder': 'Nhập số điện thoại của bạn',
  // Liên kết cũ theo từng thành viên (?member_id=…) vẫn còn trong các
  // nhóm chat. Trên các liên kết đó, ô nhập được điền sẵn ID thành viên.
  'share.pin.memberIdLabel': 'ID thành viên',
  'share.pin.memberIdPlaceholder': 'Dán ID thành viên của bạn',
  'share.pin.legacyLinkHint': 'Liên kết này đã xác định bạn — chỉ cần nhập mã PIN.',
  'share.pin.legacyHeading': 'Nhập mã PIN của bạn',
  'share.pin.legacyBody': 'Dùng mã PIN 6 số do quản trị viên nhóm cấp. Áp dụng cho cả thành viên khách và thành viên đã có tài khoản.',
  'share.pin.pinLabel': 'Mã PIN',
  'share.pin.pinPlaceholder': 'Mã PIN 6 số',
  'share.pin.submit': 'Đăng nhập',
  'share.pin.submitting': 'Đang đăng nhập…',
  'share.pin.toast.invalidPin': 'Sai mã PIN. Vui lòng thử lại.',
  'share.pin.toast.locked': 'Quá nhiều lần thử. Liên hệ quản trị viên để đặt lại.',
  'share.pin.toast.rateLimited': 'Chậm lại. Thử lại sau một phút.',
  'share.pin.toast.pinRequired': 'Thành viên này chưa đặt PIN. Liên hệ quản trị viên.',
  'share.pin.toast.archived': 'Thành viên này đã được lưu trữ.',
  'share.pin.toast.invalidShareToken': 'Link đăng nhập này không còn hợp lệ. Hãy nhờ quản trị viên gửi lại link mới.',
  'share.pin.toast.limiterUnavailable':
    'Đăng nhập tạm thời không khả dụng. Vui lòng thử lại sau.',
  'share.pin.toast.networkError': 'Lỗi mạng. Vui lòng thử lại.',
  'share.pin.toast.success': 'Chào mừng bạn quay lại.',
  // Hiển thị khi đăng nhập dẫn tới tạo tài khoản — thành viên chưa có
  // tài khoản nên bước tiếp theo là tạo tài khoản.
  'share.pin.toast.onboarding': 'Đã đăng nhập. Hãy tạo tài khoản của bạn.',
  'share.pin.missingToken.title': 'Liên kết mời không hợp lệ',
  'share.pin.missingToken.body': 'Nhờ người gửi lại liên kết cho bạn.',
  'share.pin.lockedNotice.title': 'Tài khoản đã bị khoá',
  'share.pin.lockedNotice.body': 'Bạn đã nhập sai PIN quá nhiều lần. Liên hệ quản trị viên nhóm để đặt lại PIN cho bạn.',
  'share.pin.lockedNotice.contactAdmin': 'Liên hệ quản trị viên',
};
