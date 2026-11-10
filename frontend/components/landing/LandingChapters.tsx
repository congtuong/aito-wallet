"use client";

import { useLocale } from "@/components/members/context/locale-context";
import { BrandWordmark } from "@/components/BrandWordmark";

import Link from "next/link";
import { ArrowRight, Check, FileScan, QrCode, ReceiptText, Users } from "lucide-react";
import { formatVnd } from "@/lib/api/index";
import { BeerClinkScene } from "./BeerClinkScene";
import { handoffBill, handoffMembers } from "./HandoffChatPanel";
import styles from "./LandingChapters.module.css";

export const proofCosts = [
  { name: "Đồ ăn", amount: 1200000 },
  { name: "Bia", amount: 360000 },
  { name: "Nước ngọt", amount: 60000 },
];
export const proofBill = handoffBill;
export const proofMembers = handoffMembers;

export function ProofChapter() {
  const { t } = useLocale();
  return (
    <div className={`${styles.proof} proof-content`}>
      <div className={`${styles.beerStage} proof-beer-stage`} aria-hidden="true">
        <BeerClinkScene />
      </div>
      <div className={`${styles.proofCopy} proof-copy`}>
        <p className={styles.kicker}>{t("landing.proof.kicker")}</p>
        <h2> {t("landing.proof.title1")} <br /> {t("landing.proof.title2")} </h2>
        <p className={styles.proofBody}> {t("landing.proof.body")} </p>
        <div className={styles.proofTags}>
          <span>{t("landing.proof.upfront")}</span>
          <span>{t("landing.proof.shares")}</span>
          <span>{t("landing.proof.settled")}</span>
        </div>
      </div>
    </div>
  );
}

export function LandingChapters({ user }: { user?: unknown }) {
  const { t } = useLocale();
  const costs = [{ name: t("landing.scanner.court"), amount: 1200000 }, { name: t("landing.scanner.shuttles"), amount: 360000 }, { name: t("landing.scanner.drinks"), amount: 60000 }];
  const faqs = [
    [t("landing.faq.account.question"), t("landing.faq.account.answer")],
    [t("landing.faq.shares.question"), t("landing.faq.shares.answer")],
    [t("landing.faq.ai.question"), t("landing.faq.ai.answer")],
    [t("landing.faq.payments.question"), t("landing.faq.payments.answer")],
  ];

  return <>
    <div className={`h-panel features-panel ${styles.chapter} ${styles.paper}`} id="landing-ai">
      <div className={styles.composition}>
        <div className="h-reveal"><p className={styles.kicker}>{t("landing.scanner.kicker")}</p><h2>{t("landing.scanner.title1")}<br />{t("landing.scanner.title2")}<br />{t("landing.scanner.title3")}</h2><p className={styles.body}>{t("landing.scanner.body")}</p><div className={styles.inlineSteps}><span>{t("landing.scanner.capture")}</span><ArrowRight /><span>{t("landing.scanner.review")}</span><ArrowRight /><span>{t("landing.scanner.split")}</span></div></div>
        <div className={`h-reveal ${styles.scanner}`}>
          <div className={styles.scanHeader}><FileScan size={22} /><span>{t("landing.scanner.header")}</span><span className={styles.status}>{t("landing.scanner.status")}</span></div>
          <div className={styles.receipt}>
            <p>{t("landing.scanner.receiptTitle")}</p>
            {costs.map(c => (
              <div key={c.name} className="ai-receipt-row">
                <span>{c.name}</span>
                <strong>{formatVnd(c.amount)}</strong>
              </div>
            ))}
            <footer><span>{t("landing.scanner.total")}</span><strong>{formatVnd(1620000)}</strong></footer>
            <div className={styles.scanBeam} />
          </div>
          <div className={`ai-parsed-badge ${styles.parsed}`}><Check size={20} /><div><strong>{t("landing.scanner.parsed")}</strong><p>{t("landing.scanner.reviewHint")}</p></div></div>
        </div>
      </div>
    </div>
    <div className={`h-panel ${styles.chapter} ${styles.mint}`} id="landing-groups">
      <div className={styles.composition}>
        <div className="h-reveal"><p className={styles.kicker}>{t("landing.groups.kicker")}</p><h2>{t("landing.groups.title1")}<br />{t("landing.groups.title2")}</h2><p className={styles.body}>{t("landing.groups.body")}</p><div className={styles.groupTags}><span>{t("landing.groups.equal")}</span><span>{t("landing.groups.items")}</span><span>{t("landing.groups.percent")}</span></div></div>
        <div className={`h-reveal ${styles.groupBoard}`}>
          <div className={styles.groupTitle}><Users /><span>{t("landing.groups.header")}</span></div>
          {[[t("landing.groups.badminton.name"),t("landing.groups.badminton.desc"),t("landing.groups.badminton.count"),'🏸'],[t("landing.groups.dinner.name"),t("landing.groups.dinner.desc"),t("landing.groups.dinner.count"),'🍲'],[t("landing.groups.trip.name"),t("landing.groups.trip.desc"),t("landing.groups.trip.count"),'↗']].map(([name,desc,count,icon],i)=><div className={`group-row-item ${styles.groupRow}`} key={name} data-color={i}><span className={styles.groupIcon}>{icon}</span><div><h3>{name}</h3><p>{desc}</p></div><span>{count}</span></div>)}
          <div className={styles.groupFoot}><Check size={18} />{t("landing.groups.footer")}</div>
        </div>
      </div>
    </div>
    <div className={`h-panel ${styles.chapter} ${styles.lavender}`} id="landing-workflow">
      <div className={styles.workflowLayout}>
        <div className="h-reveal"><p className={styles.kicker}>{t("landing.workflow.kicker")}</p><h2>{t("landing.workflow.title1")}<br />{t("landing.workflow.title2")}</h2><p className={styles.body}>{t("landing.workflow.body")}</p></div>
        <div className={styles.workflow}>{[
          {icon:ReceiptText,title:t("landing.workflow.record.title"),text:t("landing.workflow.record.body"),detail:t("landing.workflow.record.detail"),value:formatVnd(1620000)},
          {icon:Users,title:t("landing.proof.shares"),text:t("landing.workflow.split.body"),detail:t("landing.workflow.split.detail"),value:formatVnd(202500)+t("landing.workflow.perPerson")},
          {icon:QrCode,title:t("landing.workflow.collect.title"),text:t("landing.workflow.collect.body"),detail:t("landing.workflow.collect.detail"),value:t("landing.workflow.collect.value")},
        ].map(({icon:Icon,title,text,detail,value},i)=><div className={`h-reveal workflow-step-card ${styles.step}`} key={title}><div className={styles.stepHead}><span>0{i+1}</span><Icon size={26} /></div><h3>{title}</h3><p>{text}</p><div className={styles.stepDemo}><small>{detail}</small><strong>{value}</strong></div></div>)}</div>
      </div>
    </div>
    <div className={`h-panel origin-panel ${styles.chapter} ${styles.navy}`} id="landing-faq">
      <div className={styles.composition}>
        <div className="h-reveal"><p className={styles.kicker}>{t("landing.faq.kicker")}</p><h2>{t("landing.faq.title1")}<br />{t("landing.faq.title2")}</h2><p className={styles.body}>{t("landing.faq.body")}</p><div className={styles.faqMark} aria-hidden="true">?</div></div>
        <div className={`h-reveal ${styles.faqList}`}>{faqs.map(([q,a],i)=><details key={q} open={i===0}><summary>{q}<span>+</span></summary><p>{a}</p></details>)}</div>
      </div>
    </div>
    <div className={`h-panel ${styles.chapter} ${styles.final}`} id="landing-start">
      <div className={`h-reveal ${styles.finalContent}`}><p className={styles.kicker}>{t("landing.start.kicker")}</p><h2>{t("landing.start.title1")}<br />{t("landing.start.title2")}<br />{t("landing.start.title3")}</h2><p>{t("landing.start.body1")}<br />{t("landing.start.body2")}</p><Link href={user ? '/t/new' : '/register'} className={styles.cta}>{t("landing.start.cta")} <ArrowRight size={20} /></Link><div className={styles.finalNotes}><span>{t("landing.proof.shares")}</span><span>{t("landing.start.qr")}</span><span>{t("landing.start.ledger")}</span></div></div>
      <footer className={styles.footer}><BrandWordmark /><span>© {new Date().getFullYear()} {t("landing.start.footer")}</span><Link href="/login">{t("landing.start.signIn")}</Link></footer>
    </div>
  </>;
}
