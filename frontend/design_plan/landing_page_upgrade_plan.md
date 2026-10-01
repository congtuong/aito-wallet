# CourtPay landing v2 — kế hoạch nâng cấp thiết kế và chuyển động

Ngày: 2026-10-01. Trạng thái: kế hoạch refinement lịch sử; yêu cầu trao toàn quyền thiết kế đã thay phạm vi bằng `showcase_direction.md`. Kết quả dựng mới và kiểm chứng nằm trong `showcase_validation.md`.
Baseline: `355d462a9f5d83be36f2f336c2a63ff4232fa5f6`, branch `phattnt/langding_page_v2`, [PR #10](https://github.com/congtuong/aito-wallet/pull/10).

## 1. Mục tiêu và thẩm quyền thiết kế

Nâng chất lượng UI hiện tại: chuyển động liền mạch, bố cục dễ đọc, tương tác đáng tin cậy, đủ tiếng Việt/Anh. Người mới cần hiểu CourtPay giúp ghi chi, chia phần và theo dõi thanh toán của nhóm, rồi tìm được CTA tạo nhóm.

Đây là refinement trên UI gốc đang chạy, không phải thay thế thế giới thị giác. Thứ tự đối chiếu: yêu cầu mới của người dùng → UI hiện tại và góp ý PR → plan này → tài liệu thiết kế cũ. Hai file `landing_page_frontend_design_plan.md` và `landing_page_copywriting_plan.md` lưu bối cảnh lịch sử; mô tả hero sáng, bảng màu toàn trang ấm, mockup cũ và nội dung chỉ dành cho cầu lông trong đó không tự động thay thế bản hiện tại.

Giả định làm việc: giữ cấu trúc kể chuyện và horizontal showcase trên desktop khi nó đạt tiêu chí khả dụng; mobile giữ luồng dọc. Chỉ thay topology nếu bằng chứng ở bước kiểm chứng cho thấy nó không đạt. Plan này không xác nhận các lỗi UI đã được sửa.

## 2. Những gì cần giữ

- CourtPay, thông điệp “Chốt sổ trước khi tan cuộc”, nguồn gốc từ hội cầu lông và ví chung cho các nhóm.
- Hero editorial: headline serif Playfair Display, tranh renaissance halftone, nền mận tối, chữ kem và nhấn hồng ấm. Không thay asset hoặc font chỉ vì muốn trông mới.
- Quả cầu lông là dấu ấn nối câu chuyện, không biến thành mascot chạy khắp trang.
- Chương thanh toán dùng xanh royal, phần giới thiệu dùng ice/navy và nhấn vàng cát. Giữ quan hệ ấm → xanh hiện tại, làm chuyển chương có chủ đích.
- Chuỗi nội dung: hero → ghi/chia minh bạch → gom tiền và chốt sổ → AI/tính năng → ba bước → nguồn gốc → CTA cuối.
- Hợp đồng user/logout, route `/register`, `/login`, `/init`, `/profile`, provider dùng chung và các flow authenticated/ghost của main.

## 3. Bằng chứng và vấn đề

| ID | Nguồn | Điều đã biết | Điều chưa được chứng minh |
|---|---|---|---|
| U1 | [Góp ý animation thô](https://github.com/congtuong/aito-wallet/pull/10#issuecomment-5918879921) | Người dùng thấy choreography chưa tinh tế | Cần đối chiếu đúng frame/clip trước khi chọn beat sửa; không gán mọi vấn đề cho easing |
| U2 | [Góp ý flip](https://github.com/congtuong/aito-wallet/pull/10#issuecomment-5918897143) | Lật thẻ vẫn thấy chữ mặt trước; code có hai mặt translucent, backdrop blur, backface hidden | Transparency, compositing và transform 3D là các giả thuyết; chưa có root cause đã tái hiện |
| U3 | [Góp ý snap](https://github.com/congtuong/aito-wallet/pull/10#issuecomment-5918953992) | Code kết hợp scrub 0.6s, snap 0.2–0.5s, delay 0.12s; tốc độ bị phản hồi là thất thường | Cần đo tại nhiều vị trí và khi cuộn nhanh rồi dừng |
| U4 | [Góp ý i18n](https://github.com/congtuong/aito-wallet/pull/10#issuecomment-5918958200) | Phần lớn copy trong LandingView viết cứng VI; locale EN mới đổi một số nút | Chưa có bộ copy v2 EN đầy đủ |
| V1 | Local UI `localhost:3001`, viewport ảnh quan sát 1264×712 | Hero CTA bị cắt dưới viewport; heading lớn và header chiếm vùng phía trên | Chưa xác minh tất cả breakpoint và zoom |
| V2 | Local UI, đang cuộn handoff | Dải xanh hẹp lộ headline bị cắt và quả cầu che thẻ trước khi mở rộng | Cần kiểm tra cả chiều cuộn ngược và tốc độ cao |
| C1 | Mã LandingView | Nav là span; có nhãn FAQ nhưng chưa có section FAQ. Reduced motion early-return vẫn giữ spacer 300dvh và margin âm handoff | Khoảng trống/chồng lớp là rủi ro cần tái hiện; FAQ không được mô tả là đã tồn tại |

149 test pass, lint riêng landing/context pass là kết quả kiểm tra trước đây, không phải bằng chứng animation đúng. Build compile được nhưng type check lỗi `AgnoAgent.pendingInterrupts` ở CopilotKit; full lint có 15 lỗi/55 warning. Ghi lại baseline và kiểm tra lại khi triển khai, không che lỗi bằng cast hoặc tắt kiểm tra.

## 4. Hướng nâng cấp theo từng chương

### Hero: giữ sức hút, mở đường cho hành động

Giữ bất đối xứng tranh bên trái/headline bên phải. Dùng type scale linh hoạt theo cả chiều rộng và chiều cao, khoảng cách header–eyebrow–headline–copy–CTA rõ ràng. Trên màn hình thấp, giảm headline/padding hoặc cho section cao theo nội dung; CTA luôn tới được bằng luồng cuộn bình thường, không bị overflow cắt mất. Mobile là composition riêng có cùng tinh thần, không ép bản desktop vào màn hẹp.

Entrance là một câu chuyển động: tranh ổn định → headline xuất hiện → copy/CTA rõ. Dải thời gian đề xuất để thử: tổng 0.7–1.1s, chênh beat 60–100ms; CTA không chờ toàn bộ decor. Parallax tranh biên độ nhỏ, tránh blur toàn viewport kéo dài. Header nhẹ hơn headline, vẫn tương phản trên từng nền và có focus dễ thấy.

### Proof: từ màn trình diễn sang bằng chứng đọc được

Giữ ý tưởng chữ cắt giấy và thẻ thanh toán. Thẻ vào theo một trục/quỹ đạo có quan hệ, ổn định thành bố cục có khoảng thở; tránh một lúc vừa xoay, bay xa, scale, blur và che chữ. Chia thành ba beat rõ: đọc thông điệp → thấy ví dụ → chuyển chương. Giới hạn góc xoay ở mức làm rõ lớp sâu, không làm các số tiền khó đọc.

SVG text cutout cần fallback HTML cho mọi tỷ lệ khung hình làm chữ bị crop, không chỉ dựa vào chiều rộng `sm`. Có bản text ngữ nghĩa cho screen reader. Giữ overlap hero/proof như một ràng buộc kỹ thuật cần kiểm tra; thay pinSpacing phải chứng minh cutout vẫn có nền tương phản, không ló hero hoặc trắng trống.

### Handoff: một cảnh chủ đạo được biên đạo kỹ

Giữ quả cầu đẩy vệt xanh và kết quả chốt sổ. Tách **lớp chuyển cảnh** khỏi **lớp thông tin thanh toán**: khi dải mask còn hẹp chỉ hiện chất liệu/quả cầu, không lộ headline bị xén và số tiền bị che. Khi nền đủ rộng mới đưa thẻ vào vùng đọc ổn định.

Storyboard mục tiêu: cầu dẫn vệt → mở sân khấu → ba khoản đi vào thẻ → số tiền/progress đạt tổng → flip → success nghỉ để đọc → rời chương. Tỷ trọng thử trên timeline chuẩn hóa: 0–25% chuyển nền, 25–40% ổn định nội dung, 40–75% gom khoản, 75–88% flip, 88–100% đọc kết quả. Đây là điểm xuất phát để thử, không phải timeline đã được duyệt hoặc thời gian tính bằng giây.

Số tiền phải khớp khoản thực sự đã nhập vào ở mỗi beat: 1.200.000 + 360.000 + 60.000 = 1.620.000 VND. Cuộn ngược phải đảo trạng thái đúng, không giữ số tiền/success của lượt trước. Một focal action mỗi beat; bớt orbit, coin và shockwave nếu chúng cạnh tranh với kết quả.

Flip dùng vỏ thẻ có bề mặt đủ kín cho nội dung và hai mặt riêng. Kiểm tra computed style và ma trận transform, backface, ancestor flattening, backdrop-filter trên Chromium/Firefox/WebKit. Giữ blur ở lớp decor tách biệt nếu nó gây compositing sai. Success nhìn sạch ở 180°, không đọc được chữ phản chiếu từ mặt trước; xác nhận cả góc 80–100° và khi scrub đảo chiều. Không coi thêm một CSS property là bằng chứng sửa xong.

### Horizontal showcase: mượt và có thể chủ động điều khiển

Giữ năm panel hiện có và đường cầu nối chúng; mỗi panel có một focal point, headline cùng hệ lưới, mức padding/radius/border thống nhất. Feature cards khác nhau ở minh họa ý nghĩa, không chỉ đổi icon; receipt AI cần thể hiện scan → dòng dữ liệu được nhận diện → tổng, với chữ vẫn đọc được. Court illustration ở panel nguồn gốc là điểm nhấn yên hơn cảnh thanh toán.

Một nguồn progress cho track, trail, shuttle và theme header; đổi theme theo phần panel thực sự nhìn thấy, tránh raw scroll đi trước scrub. Thử snap cố định khoảng 0.3s và scrub khoảng 0.2–0.3s, delay 0.15–0.2s để giảm cảm giác hai lớp đuổi nhau; đo rồi chọn, không xem các con số này là đáp án. Snap gần nhất, không dự đoán nhảy nhiều panel; input mới phải hủy snap đang chạy. Không snap lại lúc người dùng đã rời khối.

Có cách chuyển panel bằng điều khiển thực, label song ngữ và focus; nav phải tới đúng nội dung bằng API của horizontal track, không anchor dọc sai tọa độ. Với keyboard, nội dung nhận focus phải nằm trong viewport. Nếu màn desktop thấp, zoom hoặc chiều dài EN khiến panel cao hơn vùng khả dụng, chuyển về luồng dọc thay vì clip nội dung hoặc lồng một scroller khó dùng.

Nhịp đọc ưu tiên hơn giành quyền cuộn. Chỉ bỏ snap hoặc thay horizontal bằng vertical nếu phép thử không đạt sau một đợt điều chỉnh; ghi rõ bằng chứng và tradeoff vào nhật ký bên dưới.

### CTA, nav và micro-interaction

Giữ CTA cuối và route theo trạng thái đăng nhập. CTA có hover/press/focus phân biệt, phản hồi 120–180ms, không dịch chuyển bố cục. Nav là link/button thực với đích có thật; nhãn FAQ hiện chưa có đích nên trước mắt loại khỏi nav hoặc thay bằng section đã tồn tại. Thêm FAQ là một quyết định nội dung riêng, cần câu trả lời sản phẩm được xác nhận.

Giữ demo ngân hàng/số tiền là minh họa; không thêm bằng chứng xã hội, cam kết chuyển tiền tự động hoặc claim tăng trưởng chưa xác nhận. Rà các câu “tiền về ví ngay” để phân biệt QR hỗ trợ thanh toán với xác nhận tiền đã về thật.

## 5. Motion, tokens và ràng buộc kỹ thuật

- Tạo tokens landing có scope: màu từng chương, chữ chính/phụ, type scale, spacing, radius, shadow và easing. Giữ Outfit cho app, Playfair/Open Sans hiện tại cho landing khi phù hợp. Số tiền dùng tabular numerals và `formatVnd()`.
- GSAP/ScrollTrigger tiếp tục là engine choreography. CSS cho hover/focus. Chỉ dùng thư viện đang có khi có nhiệm vụ rõ; không bổ sung Lenis/Motion hoặc smooth-scroll toàn app để che lỗi snap.
- Các loop như scan/orbit/flutter chỉ chạy khi vùng liên quan nhìn thấy và tab không hidden. Scope selector về landing; cleanup timeline, matchMedia, timer, image callbacks và RAF khi unmount.
- Reduced motion: flow dọc tự nhiên, bỏ pin/snap/chuyển động không gian dài, bỏ spacer/margin phụ thuộc pin; hiện thông tin kết quả tĩnh, không mất nội dung. Locale đổi hoặc resize không tạo trigger trùng hay nhảy về đầu trang.
- Tách LandingView thành các section và hook choreography khi cần cho từng giai đoạn, giữ public props. Cấu trúc đề xuất: HeroSection, ProofSection, HandoffSection, ShowcaseSection và hook quản lý motion; tránh refactor toàn frontend trước khi sửa lỗi.
- Copy mới có key VI/EN trong `lib/i18n/locales/{vi,en}/landing.ts`, gồm nav, demo labels, CTA, aria labels, thông báo và footer. Không dùng index làm identity của copy dịch; không đổi locale bằng reload.

## 6. Thứ tự triển khai và cổng nghiệm thu

| Giai đoạn | Công việc | Bằng chứng để đóng |
|---|---|---|
| P0 — baseline | Đọc plan, kiểm tra branch/main/PR hiện tại, lưu screenshot và clip lỗi U1–U4; ghi build/lint baseline | Có before ở đúng viewport/locale và mô tả trigger; conflict GitHub được kiểm tra lại, không dựa vào snapshot cũ |
| P1 — nền đúng | i18n v2, hero overflow, nav có đích, reduced-motion layout, flip sạch | VI/EN không lẫn copy; CTA tới được; cả hai mặt flip và flow reduced motion đạt |
| P2 — choreography | Proof → handoff storyboard, progress/số tiền, snap và header đồng bộ | Clip cuộn chậm/nhanh/ngược không double-settle, xuyên chữ, số tiền sai hoặc ló nền |
| P3 — craft | Tokens, hierarchy, feature/AI illustration, CTA/focus, mobile composition | Before/after cùng viewport; giữ rõ bản sắc hero và mỗi chương có một focal point |
| P4 — kiểm chứng | Test hành vi, kiểm tra trình duyệt, hiệu năng, đối chiếu PR comments | Mọi ID có bằng chứng after, lỗi ngoài scope được ghi riêng; chưa đạt không đánh dấu hoàn thành |

## 7. Ma trận kiểm chứng khi code

- Viewport: 390×844 và 360×640 mobile; 768×1024 tablet; 1024×768 breakpoint; 1366×768 và 1440×900 desktop. Thêm 844×390 landscape và zoom 200% cho overflow/focus.
- Mỗi lớp layout kiểm tra VI/EN; desktop full-motion và reduced-motion; mobile full-motion và reduced-motion; guest và authenticated menu/CTA.
- Chromium kiểm tra toàn journey; Firefox/WebKit kiểm tra ít nhất flip, pin/snap và layout. Nếu môi trường thiếu engine, ghi rõ chưa kiểm chứng, không suy diễn pass.
- Input: wheel chậm, flick qua nhiều panel rồi dừng, cuộn ngược giữa flip/snap, kéo scrollbar, touch swipe, Tab/Shift+Tab, resize và locale đổi giữa journey. Không mất focus, bị bắt cuộn vô hạn hay nhảy về đầu.
- Flip: screenshot/clip ở 0°, khoảng 90°, 180° và đảo chiều. Snap: cùng khoảng cách phải settle gần tương đương; thời gian mục tiêu sau nhả input ≤0.6s, không có lần chỉnh thứ hai sau khi đã dừng. Chỉ chốt ngưỡng sau khi ghi baseline thực tế.
- Khả dụng: body dễ đọc, contrast chữ thường ≥4.5:1; target tương tác tối thiểu 44px khi khả thi; header không che focus/heading, thông tin không chỉ tồn tại trong SVG bị aria-hidden.
- Hiệu năng: trace cùng máy/viewport trước–sau tại proof, flip và showcase; mục tiêu frame budget khoảng 16.7ms trên màn 60Hz, không tụt liên tục vì blur/canvas/layout. Ghi điều kiện đo; không hứa “60fps mọi thiết bị”. Không loop offscreen; không tăng số ScrollTrigger sau mount/unmount.
- Test có ý nghĩa: đủ keys VI/EN, nav/CTA và user state, lifecycle cleanup; browser kiểm tra reduced motion, face visibility, scroll interruption. Test GSAP mock không thay thế clip thực tế.
- Chạy lint scoped trước, `bun test`, rồi build/full lint theo repo. So lỗi với baseline; không sửa ngoài landing bằng thay đổi tùy tiện để báo xanh.
- Một đợt quan sát batched desktop/mobile, sửa các lỗi thấy được trong một đợt, xác nhận tối đa một đợt nữa. Ghi lỗi còn lại cụ thể; tránh vòng polish không giới hạn. Chỉ mở đợt mới khi có lỗi mới hoặc thay đổi phạm vi.

## 8. Quy trình đọc lại và tự phản biện

Trước mỗi batch code: đọc mục 1–2, ID liên quan ở mục 3, phase ở mục 6 và cổng kiểm chứng mục 7. Nêu một mục tiêu cụ thể của batch, ví dụ “U2: mặt trước không còn đọc được sau flip”, thay vì “làm đẹp hơn”.

Sau batch, trả lời bằng bằng chứng:

1. Chuyển động mới giúp hiểu sản phẩm hoặc giữ dấu ấn nào? Nếu bỏ nó, người xem mất gì?
2. UI vẫn là bản gốc được nâng cấp, hay đã đổi palette/font/topology mà chưa có lý do?
3. Có đang che root cause bằng blur, opacity, delay dài hoặc thư viện scroll mới?
4. Cả người cuộn nhanh và người đọc chậm đều kiểm soát được hành trình không?
5. EN, màn thấp, keyboard và reduced motion có được nghiệm thu ngang với desktop VI không?
6. Có claim sản phẩm mới, scope ngoài landing hoặc regression provider mà plan không cho phép không?
7. Bằng chứng nào sẽ khiến mình bác bỏ lựa chọn vừa làm? Đã thử tình huống đó chưa?

Nếu một câu trả lời chỉ dựa vào cảm giác hoặc test không bao phủ hành vi, giữ mục đó **chưa đạt**. Sửa cục bộ hoặc khôi phục batch khi tradeoff không đạt, rồi cập nhật quyết định; thay đổi định hướng lớn phải có yêu cầu người dùng mới hoặc bằng chứng và lý do rõ trong plan.

### Nhật ký quyết định — cập nhật khi triển khai

| Ngày/batch | ID và giả thuyết | Phương án chọn / phương án bỏ | Bằng chứng before–after | Tradeoff, phản biện | Trạng thái |
|---|---|---|---|---|---|
| 2026-10-01 / plan | U1–U4, V1–V2, C1 | Refinement theo baseline; giữ hero và câu chuyện; plan cũ chỉ là lịch sử | Đọc code và quan sát local desktop; chưa có after | Mobile, flip root cause và snap chưa kiểm chứng đầy đủ | Kế hoạch; chưa code |
| 2026-10-01 / proof vortex | U1, yêu cầu mới: chữ mờ dần, thẻ cuộn xoáy vào tâm | Chỉ sửa proof timeline: spiral thuận chiều, 1.5 vòng, thu nhỏ và fade; fill của mask chuyển trắng ngay khi thẻ vào | Chromium 1440×900: các mốc 0.28/0.4/0.65/0.8 và cuộn ngược; cuối về tâm, opacity 0, chữ trắng; không lỗi runtime; mobile 390×844 không overflow; scoped lint đạt | Giữ nguyên breakpoint xl của thẻ và fallback reduced motion; không triển khai lại batch nâng cấp đã bị hủy. Typecheck còn lỗi CopilotKit có sẵn ngoài scope | Đã triển khai local, chưa push |

## 9. Hoàn thành nâng cấp khi nào?

Thử nghiệm mới theo yêu cầu: Lenis chỉ trên landing, lerp 0.085, touch native; timeline chuyển sang scrub trực tiếp, tạm tắt snap showcase để đánh giá quán tính. Chromium: một wheel 600px tiến dần 180 → 452 → 568 → 599px, không lỗi runtime; scoped lint đạt. Đây là thử nghiệm cảm giác cuộn, chưa nghiệm thu nâng cấp tổng thể và chưa push.

U1–U4 được xử lý với bằng chứng thực tế, V1–V2/C1 có kết quả kiểm tra; bản sắc và routes mục 2 được giữ; ma trận thiết bị/locale/input có kết quả hoặc giới hạn công khai; code/test đạt theo scope; nhật ký giải thích các tradeoff. PR mô tả đúng trạng thái cuối cùng và các lỗi còn tồn tại. Việc viết xong plan hôm nay chỉ hoàn thành yêu cầu **lập kế hoạch**, không hoàn thành nâng cấp UI.

