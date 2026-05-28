# Landing Page Frontend Design Plan

## Mục tiêu thiết kế
Thiết kế lại landing page giới thiệu CourtPay theo hướng premium, rõ ràng, và đặc thù cho ngữ cảnh badminton group finance. Trang mới nên giảm bớt cảm giác trình diễn kỹ thuật quá nặng, tăng khả năng hiểu sản phẩm nhanh, nhưng vẫn giữ chất lượng thị giác đủ nổi bật.

## Đọc lại thiết kế hiện tại
Landing page hiện tại đang có các đặc điểm mạnh:
- Hero rất ấn tượng với nhiều lớp 3D floating glass elements
- Dùng gradient typography mạnh và bề mặt glassmorphism rõ nét
- Có product mockup desktop + mobile giúp người xem hình dung sản phẩm ngay
- Flow nội dung hợp lý: hero → mockup → features → how it works → AI → final CTA

Các điểm nên xem lại:
- Hero đang khá nặng về hiệu ứng, có thể làm loãng thông điệp chính
- Một số motion dạng pin / horizontal / parallax phục vụ spectacle nhiều hơn clarity
- Một vài phần visual hơi giống SaaS showcase chung, chưa đủ “badminton group” character

## Hướng mỹ thuật đề xuất
### Aesthetic direction
**Editorial sport-finance premium**

Trang nên mang cảm giác kết hợp giữa:
- sự chính xác của dashboard tài chính
- năng lượng của cộng đồng chơi thể thao
- độ sạch và sáng của một sản phẩm premium hiện đại

Thay vì “3D UI galaxy”, hướng mới nên là:
- crisp editorial layout
- strong type hierarchy
- glass surfaces có kiểm soát
- motion tinh gọn, có chủ đích
- hình khối gợi chuyển động sân đấu / quỹ đạo cầu lông / nhịp thanh toán

## Cảm xúc thương hiệu cần truyền tải
- Nhanh
- Minh bạch
- Gọn
- Tin cậy
- Hiện đại
- Dành riêng cho nhóm chơi badminton, không phải generic fintech

## Cấu trúc trang đề xuất
## 1. Hero
**Mục tiêu:** trong 3 giây đầu phải trả lời được CourtPay là gì, dành cho ai, và tại sao khác biệt.

**Bố cục đề xuất**
- Cột trái: headline, subheadline, CTA
- Cột phải: hero composition gồm dashboard crop + payment card + receipt fragment
- Một trust strip nhỏ dưới CTA

**Visual treatment**
- nền sáng ấm với gradient kem vàng nhạt → cam đào rất mềm
- các khối UI nổi vừa đủ, không cần bay quá nhiều lớp 3D
- highlight bằng đỏ hồng đậm, coral pink và cam đào thay cho emerald/cobalt generic

## 2. Product proof section
**Mục tiêu:** cho thấy CourtPay là công cụ vận hành thật, không chỉ là concept.

**Bố cục**
- mockup dashboard lớn ở trung tâm
- mobile payment portal chồng nhẹ ở một góc
- các annotation callout chỉ vào: debt tracking, activity feed, QR payment, verification

## 3. Feature architecture section
**Mục tiêu:** gom lợi ích thành 4 khối rõ ràng.

**Cards đề xuất**
- Automated Splits
- Receipt AI
- Transparent Ledger
- Guest / Ghost Member Payments

**Thiết kế card**
- card cao, bo lớn, ít text nhưng hierarchy rõ
- icon style thống nhất, không quá “app template”
- mỗi card có một visual metaphor riêng

## 4. How it works
**Mục tiêu:** giải thích đơn giản, scan nhanh.

**Đề xuất**
- bỏ horizontal pinned scroll nếu muốn trang dễ đọc hơn
- thay bằng 3-step vertical sequence hoặc zig-zag timeline
- mỗi bước có số thứ tự lớn và một mini visual riêng

## 5. AI section
**Mục tiêu:** biến AI thành capability hữu ích, trực quan.

**Thiết kế đề xuất**
- receipt scanner card ở trung tâm
- animation scan line nhẹ
- line items highlight theo từng nhịp
- có before/after feel: receipt photo → structured bill

## 6. Final CTA
**Mục tiêu:** kết thúc gọn và dứt khoát.

**Đề xuất**
- một CTA block lớn với nền đậm hơn hero
- copy ngắn, quyết đoán
- chỉ giữ một CTA chính

## Visual system đề xuất
## Typography
Nên tránh cảm giác quá generic. Cần một cặp font có cá tính rõ hơn bản hiện tại.

**Định hướng font pairing**
- Display: một sans mạnh, condensed hoặc sharp geometric để dùng cho headline
- Body: một sans sạch, dễ đọc cho mô tả và UI labels

**Yêu cầu**
- headline phải đủ lực để đứng riêng, kể cả khi bỏ bớt hiệu ứng
- body text phải rõ ở cả nền sáng và surface glass
- số tiền / tài chính nên có kiểu hiển thị nổi bật, chắc tay

## Color direction
### Primary palette do người dùng chọn
- `#CA2851` — đỏ hồng đậm: màu thương hiệu chính, dùng cho CTA chính, headline accent, active state, glow mạnh và các điểm nhấn cần quyền lực.
- `#FF6766` — coral pink: màu chuyển tiếp giàu năng lượng, dùng cho hover state, badge, highlight phụ, icon background và gradient midpoint.
- `#FFB173` — cam đào: màu ấm để tạo cảm giác thân thiện, dùng cho surface glow, illustration accent, card tint và secondary visual details.
- `#FFE3B3` — kem vàng nhạt: màu nền ấm, dùng cho page background, soft panels, subtle section wash và vùng nghỉ thị giác.

### Gradient chủ đạo
Dùng gradient thương hiệu theo hướng ấm, thể thao, giàu năng lượng:

```css
background: linear-gradient(135deg,
  #CA2851 0%,
  #FF6766 35%,
  #FFB173 70%,
  #FFE3B3 100%
);
```

Gradient này nên xuất hiện ở:
- hero headline accent hoặc underline lớn
- CTA glow / button background
- badge "CourtPay 2.0 is live"
- decorative shuttle-flight path
- final CTA panel

### Accent usage
- `#CA2851` cho CTA chính, trạng thái active, financial urgency và các con số cần nhấn mạnh.
- `#FF6766` cho hover, success highlight mềm, icon tint và các điểm chuyển động.
- `#FFB173` cho warm glow, card depth, motion trail và background ornament.
- `#FFE3B3` cho nền sáng, glass surface tint và section divider mềm.

### Neutral support
- Text chính vẫn cần graphite / near-black để đảm bảo contrast.
- Surface chính nên dùng ivory/off-white thay vì trắng lạnh để hợp palette ấm.
- Không dùng emerald/cobalt làm màu chủ đạo trong landing page mới; nếu cần trạng thái tài chính, dùng semantic color rất tiết chế hoặc map lại theo palette này.

### Light theme balance
Light theme nên dùng palette theo hướng sáng, ấm, sạch; `#FFE3B3` là nền khí quyển, còn `#CA2851` là điểm nhấn có kiểm soát.

**Token đề xuất**
- `background`: `#FFF7EA` hoặc `#FFF3DF` — nền kem ấm, ít vàng hơn `#FFE3B3` để không bị gắt trên diện rộng.
- `background-accent`: `#FFE3B3` — dùng cho radial glow, section wash, decorative panels.
- `surface`: `rgba(255, 255, 255, 0.78)` — glass card chính.
- `surface-warm`: `rgba(255, 227, 179, 0.42)` — card phụ hoặc vùng quote/feature mềm.
- `surface-strong`: `#FFFFFF` — mockup dashboard, modal, nội dung cần đọc lâu.
- `text-primary`: `#2A1218` — đỏ nâu rất đậm, hợp palette hơn pure black.
- `text-secondary`: `#6F3B3C` — dùng cho mô tả, metadata, helper copy.
- `text-muted`: `#9B6B62` — dùng rất tiết chế, tránh body text dài.
- `primary`: `#CA2851` — CTA chính, active nav, key headline accent.
- `primary-hover`: `#B51F45` — hover CTA trong light theme.
- `secondary`: `#FF6766` — badge, icon fill, hover highlight, secondary emphasis.
- `tertiary`: `#FFB173` — glow, illustration accent, warm dividers.
- `border`: `rgba(202, 40, 81, 0.14)` — viền card và navbar.
- `border-strong`: `rgba(202, 40, 81, 0.28)` — focus card, selected state.
- `shadow-primary`: `0 24px 70px rgba(202, 40, 81, 0.18)`.

**Cách dùng**
- CTA chính dùng nền `#CA2851`, chữ trắng, glow coral/peach phía sau.
- Hero gradient chỉ nên dùng trên headline accent, không phủ toàn bộ text dài.
- Card nền trắng/kem, border đỏ hồng rất nhẹ để giữ cảm giác premium.
- `#FFB173` và `#FFE3B3` không dùng làm chữ trên nền sáng vì contrast yếu.

### Dark theme balance
Dark theme không nên đảo ngược palette trực tiếp. Giữ nền tối đỏ-nâu/graphite, dùng coral và peach như ánh sáng phát ra từ UI.

**Token đề xuất**
- `background`: `#160B10` — nền đỏ đen sâu, giữ liên hệ với brand.
- `background-elevated`: `#211017` — section hoặc container cao hơn nền.
- `surface`: `rgba(42, 18, 24, 0.74)` — glass card tối.
- `surface-warm`: `rgba(202, 40, 81, 0.10)` — panel phụ có tint brand.
- `surface-strong`: `#2A1218` — dashboard mockup/card quan trọng.
- `text-primary`: `#FFF7EA` — chữ chính, ấm hơn trắng lạnh.
- `text-secondary`: `#FFD5C2` — mô tả và label có độ sáng vừa phải.
- `text-muted`: `#C99082` — metadata, caption; không dùng cho body text quan trọng.
- `primary`: `#FF6766` — CTA chính trong dark theme nên dùng coral để nổi hơn `#CA2851`.
- `primary-hover`: `#FF7D77` — hover CTA, vẫn giữ độ sáng.
- `brand-deep`: `#CA2851` — dùng cho shadow, border, background glow, active underline.
- `tertiary`: `#FFB173` — small highlights, scan line glow, decorative chart/path.
- `cream`: `#FFE3B3` — chỉ dùng cho text lớn/number accent hoặc glow rất nhẹ, không phủ nền lớn.
- `border`: `rgba(255, 179, 115, 0.16)` — viền card tối.
- `border-strong`: `rgba(255, 103, 102, 0.34)` — focus/selected state.
- `shadow-primary`: `0 28px 90px rgba(202, 40, 81, 0.34)`.

**Cách dùng**
- CTA trong dark theme nên dùng `#FF6766` với chữ `#160B10` hoặc trắng tùy contrast thực tế; ưu tiên test contrast trước khi chốt.
- `#CA2851` trên nền tối đẹp nhưng không đủ sáng cho text nhỏ; dùng làm glow, border hoặc nền lớn có chữ trắng.
- `#FFE3B3` dùng làm highlight nhỏ, number accent, hoặc rim light; không dùng làm background diện rộng trong dark theme.
- Bề mặt glass tối cần border peach/coral nhẹ để không chìm vào nền.

### Theme gradient rules
- Light hero gradient: `linear-gradient(135deg, #CA2851 0%, #FF6766 38%, #FFB173 72%, #FFE3B3 100%)`.
- Dark hero glow: `radial-gradient(circle at 30% 20%, rgba(202,40,81,.38), transparent 34%), radial-gradient(circle at 70% 10%, rgba(255,103,102,.24), transparent 30%), linear-gradient(135deg, #160B10 0%, #211017 58%, #3A1822 100%)`.
- CTA glow light: `0 18px 50px rgba(202, 40, 81, 0.28)`.
- CTA glow dark: `0 18px 60px rgba(255, 103, 102, 0.34)`.

### Accessibility and contrast rules
- Không dùng `#FFE3B3` hoặc `#FFB173` cho body text trên nền sáng.
- Không dùng `#CA2851` làm text nhỏ trên nền dark; dùng `#FF6766` hoặc `#FFD5C2` thay thế.
- Body text phải đạt contrast tối thiểu 4.5:1; secondary text tối thiểu 3:1 và chỉ dùng cho text phụ.
- Focus ring nên dùng `#FF6766` ở dark theme và `#CA2851` ở light theme, độ dày 2–3px.
- Functional states không chỉ dựa vào màu; payment success/pending/error cần thêm icon, label hoặc pattern.

## Surfaces
- glassmorphism vẫn giữ, nhưng ít layer hơn
- border mềm, blur tinh tế, shadow có chiều sâu nhưng không đục
- tránh quá nhiều khối nổi cạnh tranh nhau trong hero

## Motion direction
Motion nên phục vụ readability, nhưng vẫn cần một khoảnh khắc đầu trang đủ ấn tượng. Cảm giác chính cần truyền tải là: thao tác nhanh, luồng tiền gọn, nhóm được quản lý rõ ràng, và mọi thứ được xử lý gần như tức thì.

### Motion concept tổng thể
**Fast settlement choreography** — mọi animation nên giống một quy trình thanh toán được gom lại, sắp xếp, xác nhận và đóng sổ.

Cảm giác chuyển động:
- nhanh nhưng không giật
- có easing mượt, dứt khoát
- các phần tử UI “snap” vào đúng vị trí như dashboard đang tự tổ chức dữ liệu
- motion có nguyên nhân: bill vào → split được tính → QR hiện ra → payment confirmed → ledger cập nhật

### Hero 3D concept đầu trang
Giữ 3D concept ở hero để tạo first impression, nhưng chuyển từ “UI galaxy” sang một scene có ý nghĩa sản phẩm hơn.

**Ý tưởng:** `3D Settlement Orbit`
- Ở trung tâm là một dashboard glass card nghiêng nhẹ trong không gian 3D.
- Xung quanh dashboard có 3 vật thể orbit:
  - receipt card đang được scan
  - QR/payment card
  - member debt chips
- Một đường shuttle-flight path màu `#FF6766 → #FFB173` bay qua scene, vừa gợi cầu lông vừa gợi luồng xử lý tiền.
- Khi scroll nhẹ, các object đang rải rác tự gom về dashboard, thể hiện “quản lý tập trung”.

**Animation hero đề xuất**
- Page load: background glow fade in 300ms.
- Hero title: stagger reveal từng dòng 80–120ms, translateY 24px → 0, opacity 0 → 1.
- 3D dashboard: scale 0.94 → 1, rotateX/rotateY về trạng thái ổn định trong 700–900ms.
- Orbit cards: xuất hiện theo thứ tự receipt → split chips → QR → confirmed badge.
- Shuttle path: stroke-dashoffset chạy một lần sau khi title xuất hiện, không loop liên tục.
- Mouse/touch parallax: rất nhẹ, tối đa 4–8px, không làm layout chóng mặt.

### Animation thể hiện nhanh gọn và quản lý
Các animation nên kể lại logic sản phẩm thay vì chỉ trang trí:

1. **Receipt intake**
   - receipt card trượt vào từ cạnh phải
   - scan line chạy qua 1 lần
   - line items highlight lần lượt

2. **Auto split**
   - các member chips xuất hiện theo stagger 40ms
   - số tiền đếm nhanh từ 0 đến giá trị cuối trong 500–700ms
   - split lines nối từ bill sang từng member chip

3. **Payment collection**
   - QR card scale nhẹ từ 0.96 → 1
   - payment success badge pop vào bằng spring nhỏ
   - debt chip đổi từ pending sang paid bằng crossfade + check icon

4. **Ledger management**
   - dashboard row mới slide vào activity feed
   - total debt number giảm mượt
   - progress indicator hoặc balance bar cập nhật bằng transform scaleX, không animate width

### Badminton as illustrated case study
Phần cầu lông không nên chỉ là decoration. Nó nên trở thành một mini case study giải thích CourtPay trong tình huống thực tế.

**Section đề xuất:** `Saturday Badminton Case Study`

**Narrative**
- Nhóm 12 người chơi tối thứ Bảy.
- Host trả trước tiền sân, cầu, nước.
- Sau trận, host upload hóa đơn.
- CourtPay AI đọc bill, chia tiền theo người tham gia.
- Thành viên nhận link/QR và thanh toán.
- Dashboard cập nhật ai đã trả, ai còn pending.

**Visual treatment**
- Một illustrated court map tối giản làm nền: đường sân cầu lông dạng line art, opacity thấp.
- Player chips đặt trên court như vị trí người chơi.
- Expense cards bay vào theo từng loại: Court Rental, Shuttlecocks, Water.
- Các đường nối từ expense cards đến player chips thể hiện split logic.
- Cuối section, tất cả converge vào ledger card: “Saturday Badminton settled”.

**Motion case study**
- Scroll-triggered sequence theo 4 bước, nhưng không pin quá lâu:
  1. Court map draw-in bằng stroke animation.
  2. Player chips fade/rise vào sân.
  3. Expense cards slide vào và tự gom vào split engine.
  4. Payment states đổi từ pending → paid theo stagger.
- Mobile: biến thành vertical story cards thay vì court map phức tạp.

### Section-level motion plan
- **Hero:** motion ấn tượng nhất, dùng 3D + orbit + shuttle path.
- **Product proof:** dashboard mockup parallax nhẹ; callout line draw-in khi vào viewport.
- **Features:** cards reveal theo stagger, hover lift 2–4px, glow đổi rất nhẹ.
- **How it works:** timeline vertical; mỗi bước animate theo cause-effect, không horizontal pinned scroll nặng.
- **AI receipt:** scan line + line-item extraction là animation chính.
- **Final CTA:** gradient glow pulse một lần khi vào viewport, không loop gây phân tâm.

### Performance và accessibility
- Ưu tiên transform/opacity; tránh animate width/height/top/left.
- Các animation chính nên nằm trong 150–300ms; hero entry có thể 700–900ms nhưng chỉ chạy một lần.
- Tất cả scroll animation cần có `prefers-reduced-motion` fallback: hiển thị trạng thái cuối, bỏ parallax/3D orbit.
- Không loop các animation lớn; chỉ loop rất nhẹ cho glow hoặc floating nếu không ảnh hưởng readability.
- Trên mobile, giảm số object 3D và tắt mouse parallax.
- Animation không được che CTA hoặc làm chậm việc người dùng đọc headline.

**Nên giữ**
- fade + rise cho text và cards
- subtle parallax cho mockup
- scan line cho AI receipt
- hover transitions rõ, nhanh, sắc
- một hero 3D concept có ý nghĩa sản phẩm

**Nên giảm**
- quá nhiều floating objects không giải thích sản phẩm
- pinned sections nặng tay
- scroll choreography khiến người dùng khó lướt nhanh nội dung
- loop animation liên tục trên các phần tử lớn

## Hình khối và motif gợi badminton
Badminton nên xuất hiện như một case study minh họa cách app xử lý một buổi chơi thật, không chỉ là hình trang trí.

Có thể dùng:
- quỹ đạo cong giống shuttle flight path, đồng thời đại diện cho luồng bill → split → pay → settled
- đường sân cầu lông dạng line art làm nền cho case study
- player chips đặt trên sân để biểu diễn nhóm người tham gia
- expense cards cho Court Rental, Shuttlecocks, Water
- oval / feather-like highlights để gợi shuttlecock mà không cần minh họa quá literal
- nhịp chéo nhẹ trong bố cục để tạo cảm giác chuyển động

Case study nên kết thúc bằng một ledger state rõ ràng: tất cả chi phí của buổi chơi đã được chia, QR đã gửi, trạng thái thanh toán đã cập nhật.

## Component ideas
- hero trust chips
- annotated dashboard mockup
- payment QR mini-card
- receipt extraction panel
- activity timeline snippet
- member state badges
- session expense chips

## Nội dung nào nên được nhấn thị giác
- CourtPay dành riêng cho badminton groups
- Chia tiền tự động
- AI đọc hóa đơn
- QR thu tiền nhanh
- Minh bạch công nợ giữa thành viên

## Nội dung nào nên làm gọn lại
- các layer decor không hỗ trợ thông điệp
- các animation chỉ để “show kỹ thuật”
- text dài trong feature cards

## Hướng triển khai trong code sau này
- giữ section architecture hiện có nhưng tinh giản interaction model
- ưu tiên hero clarity và mockup quality
- đưa hardcoded "Ghost Members" copy về cùng hệ i18n
- thiết kế lại section How it works theo chiều dọc hoặc staggered layout
- tái dùng palette/tokens nhất quán giữa hero, mockup, AI, và footer

## Deliverables mong muốn từ bản redesign
- một landing page dễ hiểu hơn ở first glance
- visual identity premium nhưng bớt generic hơn
- nội dung sát với product value thực tế
- motion vừa đủ để tăng cảm giác polished, không cản việc đọc
