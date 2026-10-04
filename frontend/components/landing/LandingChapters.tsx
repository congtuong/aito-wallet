"use client";

import Link from "next/link";
import { ArrowRight, Check, FileScan, QrCode, ReceiptText, Users } from "lucide-react";
import { formatVnd } from "@/lib/api";
import styles from "./LandingChapters.module.css";

const costs = [{ name: "Sân cầu · 2 giờ", amount: 1200000 }, { name: "Cầu lông", amount: 360000 }, { name: "Nước uống", amount: 60000 }];
const names = ["Phát", "Tường", "Đạt", "Quân", "Thư", "Linh", "An", "Minh"];
const faqs = [
  ["Người trong nhóm có cần tạo tài khoản?", "Host quản lý ví nhóm. Với khách vãng lai, bạn có thể gửi link thanh toán riêng để họ xem phần tiền mà không cần đăng ký."],
  ["Không phải ai cũng tham gia mọi khoản chi?", "Bạn chọn người tham gia cho từng khoản. CourtPay hỗ trợ chia đều, theo món hoặc theo tỷ lệ — người vắng không phải gánh phần của người khác."],
  ["AI đọc hóa đơn có thay tôi quyết định không?", "AI giúp lấy thông tin từ hóa đơn. Bạn kiểm tra số tiền, các khoản và người tham gia trước khi ghi nhận."],
  ["Làm sao biết ai đã thanh toán?", "Theo dõi khoản thanh toán và số dư từng thành viên ngay trong nhóm. Với kết nối ngân hàng được cấu hình, CourtPay hỗ trợ đối soát tiền về."],
];

export function ProofChapter() {
  return <div className={`${styles.proof} proof-content`}>
    <div className={styles.proofCopy}>
      <p className={styles.kicker}>Công nợ rõ ràng, cuộc vui trọn vẹn.</p>
      <h2>Một người ứng.<br />Cả hội cùng chia.</h2>
      <p>Không còn một chiếc bill dài và tám phép tính nhẩm. Ghi khoản chi một lần, CourtPay chia đúng phần cho từng người.</p>
      <div className={styles.proofNote}><Users size={20} /><span>Ví nhóm Cầu lông thứ 7<br /><strong>8 người · 3 khoản chi</strong></span></div>
    </div>
    <div className={`${styles.splitBoard} proof-board`}>
      <div className={styles.bill}>
        <div className={styles.billTop}><ReceiptText /><span>Host đã ứng trước</span></div>
        <strong className={styles.billTotal}>{formatVnd(1620000)}</strong>
        {costs.map(c => <div className={styles.billLine} key={c.name}><span>{c.name}</span><strong>{formatVnd(c.amount)}</strong></div>)}
        <div className={styles.billBottom}>Chia đều cho 8 người <ArrowRight size={18} /></div>
      </div>
      <div className={styles.shares}>
        <p>Mỗi người một phần, không ai phải đoán.</p>
        <div className={styles.shareGrid}>{names.map((n,i) => <div className="proof-share" key={n}><span className={styles.avatar} data-color={i%4}>{n[0]}</span><span>{n}</span><strong>{formatVnd(202500)}</strong></div>)}</div>
        <div className={styles.reconcile}><Check size={16} /> 8 × {formatVnd(202500)} = {formatVnd(1620000)}</div>
      </div>
    </div>
  </div>;
}

export function LandingChapters({ user }: { user?: unknown }) {
  return <>
    <div className={`h-panel features-panel ${styles.chapter} ${styles.paper}`} id="landing-ai">
      <div className={styles.composition}>
        <div className="h-reveal"><p className={styles.kicker}>Hóa đơn vào. Khoản chi ra.</p><h2>Bớt nhập tay.<br />Thêm thời gian<br />cho cả hội.</h2><p className={styles.body}>Chụp hóa đơn, để AI đọc các khoản. Bạn kiểm tra lại, chọn người tham gia rồi ghi vào ví nhóm.</p><div className={styles.inlineSteps}><span>Chụp</span><ArrowRight /><span>Kiểm tra</span><ArrowRight /><span>Chia tiền</span></div></div>
        <div className={`h-reveal ${styles.scanner}`}>
          <div className={styles.scanHeader}><FileScan size={22} /><span>Đọc hóa đơn</span><span className={styles.status}>Chờ bạn kiểm tra</span></div>
          <div className={styles.receipt}><p>Buổi cầu Thứ 7</p>{costs.map(c=><div key={c.name}><span>{c.name}</span><strong>{formatVnd(c.amount)}</strong></div>)}<footer><span>Tổng cộng</span><strong>{formatVnd(1620000)}</strong></footer><div className={styles.scanBeam} /></div>
          <div className={styles.parsed}><Check size={20} /><div><strong>Đã nhận diện 3 khoản</strong><p>Rà lại thông tin trước khi ghi nhận.</p></div></div>
        </div>
      </div>
    </div>
    <div className={`h-panel ${styles.chapter} ${styles.mint}`} id="landing-groups">
      <div className={styles.composition}>
        <div className="h-reveal"><p className={styles.kicker}>Không chỉ cho một hội cầu.</p><h2>Một ví chung.<br />Nhiều cuộc vui.</h2><p className={styles.body}>Bữa lẩu, chuyến đi hay tiền nhà mỗi tháng. Chọn cách chia phù hợp với nhóm, không ép mọi người vào cùng một công thức.</p><div className={styles.groupTags}><span>Chia đều</span><span>Theo món</span><span>Theo tỷ lệ</span></div></div>
        <div className={`h-reveal ${styles.groupBoard}`}>
          <div className={styles.groupTitle}><Users /><span>Nhóm của bạn</span></div>
          {[['Hội cầu Thứ 7','Sân, cầu, nước','8 người','🏸'],['Bữa lẩu cuối tuần','Ai ăn món nào, chia món đó','6 người','🍲'],['Chuyến đi Đà Lạt','Cùng góp, cùng theo dõi','4 người','↗']].map(([name,desc,count,icon],i)=><div className={styles.groupRow} key={name} data-color={i}><span className={styles.groupIcon}>{icon}</span><div><h3>{name}</h3><p>{desc}</p></div><span>{count}</span></div>)}
          <div className={styles.groupFoot}><Check size={18} />Lịch sử chung. Phần tiền riêng. Rõ cho mọi người.</div>
        </div>
      </div>
    </div>
    <div className={`h-panel ${styles.chapter} ${styles.lavender}`} id="landing-workflow">
      <div className={styles.workflowLayout}>
        <div className="h-reveal"><p className={styles.kicker}>Từ ứng tiền đến chốt sổ.</p><h2>Ba bước.<br />Không thêm một việc.</h2><p className={styles.body}>CourtPay lo phần tính toán và theo dõi. Bạn vẫn là người quyết định cách chia.</p></div>
        <div className={styles.workflow}>{[
          {icon:ReceiptText,title:'Ghi bill',text:'Chụp hóa đơn hoặc nhập khoản chi. Mọi khoản nằm trong cùng một sổ.',detail:'Sân + cầu + nước',value:formatVnd(1620000)},
          {icon:Users,title:'Chia đúng phần',text:'Chọn người tham gia, chia đều hoặc tùy chỉnh. Xem phần tiền trước khi lưu.',detail:'8 người tham gia',value:formatVnd(202500)+' / người'},
          {icon:QrCode,title:'Thu và theo dõi',text:'Gửi QR hoặc link riêng. Biết ai đã trả, ai còn thiếu, không lục tin nhắn.',detail:'Một danh sách rõ ràng',value:'Tiền về, sổ cập nhật'},
        ].map(({icon:Icon,title,text,detail,value},i)=><div className={`h-reveal ${styles.step}`} key={title}><div className={styles.stepHead}><span>0{i+1}</span><Icon size={26} /></div><h3>{title}</h3><p>{text}</p><div className={styles.stepDemo}><small>{detail}</small><strong>{value}</strong></div></div>)}</div>
      </div>
    </div>
    <div className={`h-panel origin-panel ${styles.chapter} ${styles.navy}`} id="landing-faq">
      <div className={styles.composition}>
        <div className="h-reveal"><p className={styles.kicker}>Trước khi tạo ví nhóm.</p><h2>Hỏi cho rõ.<br />Chơi cho vui.</h2><p className={styles.body}>Sinh ra từ những buổi cầu lông, thiết kế cho mọi hội nhóm có khoản chi chung.</p><div className={styles.faqMark} aria-hidden="true">?</div></div>
        <div className={`h-reveal ${styles.faqList}`}>{faqs.map(([q,a],i)=><details key={q} open={i===0}><summary>{q}<span>+</span></summary><p>{a}</p></details>)}</div>
      </div>
    </div>
    <div className={`h-panel ${styles.chapter} ${styles.final}`} id="landing-start">
      <div className={`h-reveal ${styles.finalContent}`}><p className={styles.kicker}>Giữ cuộc vui. Bỏ chuyện đòi tiền.</p><h2>Buổi sau gặp lại,<br />chỉ còn chuyện vui<br />để nhắc.</h2><p>Tạo nhóm, ghi khoản chi đầu tiên.<br />Phần còn lại có CourtPay đồng hành.</p><Link href={user ? '/init' : '/register'} className={styles.cta}>Tạo ví nhóm <ArrowRight size={20} /></Link><div className={styles.finalNotes}><span>Chia đúng phần</span><span>QR cho từng người</span><span>Sổ chung minh bạch</span></div></div>
      <footer className={styles.footer}><span>CourtPay</span><span>© {new Date().getFullYear()} · Chia đúng, thu đủ, chơi vui.</span><Link href="/login">Đăng nhập</Link></footer>
    </div>
  </>;
}
