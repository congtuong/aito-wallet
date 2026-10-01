# CourtPay — nghiên cứu animation gom tiền từ Awwwards

Ngày nghiên cứu: 2026-10-01. Phạm vi: báo cáo và đề xuất; **chưa triển khai hướng thiết kế mới**.

## Kết luận

Nên chuyển cảnh gom tiền từ sơ đồ mạng sang một sân khấu tập trung vào ví và những khoản đóng góp dễ đọc. Giữ card thẳng đứng, giữ cảm giác cuộn Lenis đã được chấp nhận. Chiều sâu đến từ vật liệu, khoảng cách và ánh sáng; một dòng xoáy phía sau hỗ trợ câu chuyện.

Đây là đề xuất cho CourtPay, không phải tuyên bố rằng các website tham khảo dùng chính animation gom tiền này.

## 1. Nhận xét từ ảnh người dùng cung cấp

- Ví ở tâm quá nhỏ so với màn hình; đường chấm và vòng tròn chiếm phần lớn trường nhìn. Người xem chú ý tới sơ đồ nhiều hơn kết quả gom tiền.
- Nền, ví và các node gần như cùng sắc xanh. Viền sáng tạo hình khối nhưng thiếu độ tách bề mặt, bóng đổ và chiều sâu.
- Các token chữ viết tắt nhỏ và capsule tiền chạy ngang khó truyền tải ai đang đóng, khoản nào vừa tới.
- Lưới chấm, đường xuyên màn hình, vòng đồng tâm và dấu cộng cùng cạnh tranh với nhau. Cảnh giống một biểu đồ kết nối hơn một khoảnh khắc chốt sổ.
- Ảnh có khoản `1.200.000 đ` đang vào và tổng `263.600 đ`: đây có thể là một khung giữa của tween, chưa đủ để kết luận dữ liệu sai. Nhưng nếu người dùng dừng ở đây, trạng thái tiền không giải thích được bằng các khoản đã nhận.

Ảnh tĩnh chỉ chứng minh bố cục tại thời điểm chụp. Độ mượt, thời lượng và chuyển động ngược cần xem trực tiếp; không suy ra từ ảnh.

## 2. Ba tham khảo có nguồn gốc rõ ràng

### EverSwap — Lusion: ẩn dụ tài chính có ý nghĩa

**Nguồn đã kiểm chứng:** Lusion mô tả trải nghiệm biến trading, lending và borrowing thành hành trình qua địa hình, sông và hồ, lấy cảm hứng từ dòng thanh khoản. Trang ghi dịch vụ 3D, WebGL và animation. Awwwards ghi SOTD ngày 22-06-2026.

[Case project của Lusion](https://lusion.co/projects/everswap/) · [Awwwards EverSwap](https://www.awwwards.com/sites/everswap)

**Bài học đề xuất:** CourtPay có thể dùng hình ảnh “nhiều dòng đóng góp trở thành một ví chung”. Chuyển động cần làm rõ việc gom tiền, thay vì dùng mạng node như một ký hiệu fintech chung chung. Không sao chép địa hình/sông vì đó là ngôn ngữ riêng của EverSwap.

**Giới hạn bằng chứng:** nội dung case xác nhận ý đồ và ẩn dụ; báo cáo này không xác nhận từng easing, camera path hoặc cơ chế cuộn của live site.

**Quan sát trực tiếp bổ sung của lượt nghiên cứu:** live EverSwap có núi xanh 3D lớn, nền xanh lam, headline serif trắng lớn và tiền cảnh mờ. Homepage Lusion hiện tại có các khối xanh/đen/trắng được chiếu sáng, đặt trong một sân khấu có khoảng trắng; khi cuộn, bố cục/vị trí vật thể thay đổi. Các quan sát này chỉ mô tả phiên bản live đang xem, không coi chúng là phiên bản của một case study/giải thưởng cũ. [EverSwap live](https://everswap.com/) · [Lusion live](https://lusion.co/)

### Igloo Inc — Abeto/Bureaux: hình thành vật thể và xây choreography trước

**Nguồn đã kiểm chứng:** case study nêu quy trình mockup xám và previs trước khi dựng hoàn chỉnh; mô phỏng particle xoáy rồi tạo hình, thay đổi màu theo tốc độ; các ice block có hình dạng riêng. Nhóm thử trực tiếp trong browser và đo hiệu năng trên thiết bị yếu. Stack được tác giả liệt kê gồm Three.js, Svelte và GSAP.

[Case study do Abeto viết trên Awwwards](https://www.awwwards.com/igloo-inc-case-study.html) · [Trang giải thưởng](https://www.awwwards.com/sites/igloo-inc)

**Bài học đề xuất:** làm một previs không texture để kiểm tra nhịp bay → tiếp nhận → chốt trước. Nếu có xoáy, nó phải kết thúc thành một hình/kết quả có nghĩa. Vật liệu của ví phải khác nền. Card chữ vẫn thẳng; hạt phía sau được phép xoáy tự do.

**Không chuyển nguyên xi:** Igloo chọn cả UI WebGL cho các hiệu ứng chữ đặc biệt. CourtPay chưa có nhu cầu tương tự; nội dung tiền và nút nên giữ HTML, dễ đọc và tương tác.

### Flying Papers — Build in Amsterdam: vật liệu làm 3D có sức thuyết phục

**Nguồn đã kiểm chứng:** case mô tả 3D sản phẩm với ánh sáng/texture gần thật, các khuyết điểm giấy nhỏ để tránh cảm giác hộp chỉ dán texture. Nhóm đơn giản hoá animation nhiều lớp sau prototype để giữ hiệu năng, đồng thời kiểm tra title đa ngôn ngữ. Stack gồm Next.js, React Three Fiber/drei, Framer Motion và Lottie.

[Case study trên Awwwards](https://www.awwwards.com/case-study-flying-papers.html)

**Bài học đề xuất:** card/ví có cạnh mỏng, ánh sáng rìa và bóng đổ rõ sẽ tạo cảm giác 3D tốt hơn thêm nhiều đường nền. Tên, số tiền và nhãn cần giữ độ đọc được ở cả VI/EN. Không cần đưa đủ bốn thư viện của reference vào CourtPay.

**Giới hạn bằng chứng:** tham khảo vật liệu và quy trình; nguồn không chứng minh một animation card hội tụ giống CourtPay.

## 3. Storyboard đề xuất cho cảnh CourtPay

Các tỷ lệ bên dưới là điểm khởi đầu cho previs, không phải thông số đã được kiểm chứng trên website tham khảo.

| Tiến độ cảnh | Hình ảnh | Ý nghĩa người xem nhận được |
|---|---|---|
| 0–15% | Ví lớn đứng giữa, 3 card khoản góp lớn ở các lớp sâu khác nhau; headline xuất hiện rõ | Đây là ví chung và những khoản sắp nhận |
| 15–35% | Card tiến lại gần theo đường cong rộng; một dòng hạt cong mờ xuất hiện phía sau | Các khoản đang hội tụ |
| 35–70% | Từng card vào vùng tiếp nhận theo thứ tự, giảm kích thước chỉ ở chặng cuối; card không tự xoay | Mỗi khoản được nhận riêng, thấy rõ tên và số tiền |
| 70–85% | Ví nhấn nhẹ khi nhận khoản cuối, tổng chuyển sang trạng thái hoàn tất | Nhóm đã nhận đủ các khoản của ví dụ |
| 85–100% | Đường bay và hạt lắng xuống; giữ kết quả đọc được rồi dẫn sang phần tiếp | Người xem có thời gian hiểu kết quả |

Ví gợi ý rộng 380–460 px ở desktop khoảng 1440 px; card góp rộng 220–280 px. Chỉ số này cần thu nhỏ phù hợp chiều cao/viewport. Bỏ lưới chấm và phần lớn đường xuyên màn hình; tối đa một quỹ đạo nền thấp tương phản. Giữ xanh royal làm chương màu, dùng bề mặt ví sáng hơn hoặc vật liệu có ánh sáng để tách tâm.

Giữ mối liên hệ với card đã thấy ở cảnh trước: cùng tên/màu/giá trị hoặc có bước chuyển rõ ràng. Không đổi card đầy đủ thành node viết tắt đột ngột.

## 4. Nguyên tắc chuyển động và số tiền

- Lenis là nguồn làm mềm cuộn đã được người dùng chấp nhận. Các cảnh bám cùng tiến độ cuộn; tránh thêm một độ trễ scrub khác lên mỗi lớp, tránh tự bật lại snap.
- Card giữ thẳng kể cả khi vị trí chạy trên đường xoáy. Độ sâu chủ yếu nằm ở lớp trước/sau, scale nhẹ và bóng; không quay chữ khó đọc.
- Tổng đã nhận bằng tổng các khoản đã tới vùng tiếp nhận. Ví dụ 1.200.000 → 1.560.000 → 1.620.000 đ, nếu dùng bộ dữ liệu 1.200.000 + 360.000 + 60.000. Không để số trung gian bất kỳ bị hiểu là số tiền đã nhận.
- Có thể tween con số rất ngắn sau một lần nhận, nhưng trạng thái hoàn tất và thanh tiến độ phải dùng cùng sự kiện nhận. Cuộn ngược trả về đúng tổng trước lần nhận đó.
- Các số tiền trên card, tổng cuối và số khoản phải thống nhất. Chữ demo cần phân biệt rõ với dữ liệu ví thật.

## 5. Mobile, giảm chuyển động và bước đánh giá tiếp theo

- Mobile: tối đa một card góp đang chuyển động, ví chiếm tâm đủ lớn, luồng dọc ngắn; không bắt người dùng đi hết một vòng xoáy dài để đọc kết quả.
- Reduced motion: bỏ xoáy/camera/particle, hiển thị các khoản và tổng ở bố cục tĩnh hoặc chuyển fade đơn giản, không giữ đoạn cuộn rỗng dài.
- WebGL, nếu cần, chỉ dựng vật liệu ví/particle; chữ và thao tác ở HTML. Nếu canvas không chạy, câu chuyện và tổng vẫn đọc được.
- Trước khi code production: dựng 2–3 keyframe và previs xám cho hướng mới, xác nhận tỷ lệ ví/card và nhịp thu tiền. Đây là bài học quy trình từ Igloo, không phải yêu cầu thêm hiệu ứng.
- Chỉ chấp nhận animation khi dừng ở bất kỳ điểm nào cũng hiểu tiền đang ở trạng thái nào; cuộn nhanh/ngược không sai tổng; mobile không tràn; VI/EN không mất chữ; không còn chạy render ngoài màn hình.

## 6. Phạm vi chưa thực hiện

Chưa sửa ứng dụng, chưa thêm thư viện hay asset 3D, chưa thay đổi PR. Nghiên cứu dựa trên ảnh người dùng và case study primary; không khẳng định reference sử dụng Lenis hoặc các thông số thời gian giống đề xuất.
