"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Open_Sans, Playfair_Display } from "next/font/google";
import { ArrowUpRight, ArrowDown, ArrowUp, Check, ChevronLeft, ChevronRight, Wallet, LogOut, UserRound, ScanLine } from "lucide-react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { MotionPathPlugin } from "gsap/MotionPathPlugin";
import { CustomEase } from "gsap/CustomEase";
import { E } from "@/lib/motion/tokens";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { useLocale } from "@/lib/locale-context";
import { formatVnd } from "@/lib/api";
import type { UserResponse } from "@/lib/types";
import { WalletScene } from "./WalletScene";
import { useLandingHydrated } from "./use-landing-hydrated";
import { showcaseCopy, contributionAmounts, contributionArrival, receivedAt } from "./showcase-copy";
import "./showcase.css";

const serif = Playfair_Display({ subsets: ["latin", "vietnamese"], weight: ["600", "700"] });
const sans = Open_Sans({ subsets: ["latin", "vietnamese"], weight: ["400", "600", "700"] });
const sum = 1620000;

export function LandingView({ user, onLogout }: { user?: UserResponse | null; onLogout?: () => void }) {
  const { locale: preferredLocale, setLocale } = useLocale();
  const hydrated = useLandingHydrated();
  const locale = hydrated ? preferredLocale : "vi";
  const c = showcaseCopy[locale];
  const rootRef = useRef<HTMLDivElement>(null);
  const lenisRef = useRef<Lenis | null>(null);
  const stageTrigger = useRef<ScrollTrigger | null>(null);
  const [received, setReceived] = useState(0);
  const [accountOpen, setAccountOpen] = useState(false);
  const [qrSvg, setQrSvg] = useState("");
  const count = contributionAmounts.reduce((n, amount, i) => received >= contributionAmounts.slice(0, i + 1).reduce((a, b) => a + b, 0) ? n + 1 : n, 0);
  const startHref = user ? "/init" : "/register";

  useEffect(() => {
    let disposed = false;
    import("qrcode").then(({ toString }) => toString("https://courtpay.example/demo/minh", { type: "svg", margin: 1, color: { dark: "#122b43", light: "#fff8ee" } })).then((svg) => { if (!disposed) setQrSvg(svg); });
    return () => { disposed = true; };
  }, []);

  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger, MotionPathPlugin, CustomEase);
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const tick = (time: number) => lenisRef.current?.raf(time * 1000);
    const change = () => {
      gsap.ticker.remove(tick); lenisRef.current?.destroy(); lenisRef.current = null;
      if (preference.matches) return;
      const lenis = new Lenis({ lerp: 0.085, smoothWheel: true, syncTouch: false, anchors: { offset: -80 }, stopInertiaOnNavigate: true, prevent: (node) => node.closest('[role="menu"], [role="dialog"]') !== null });
      lenis.on("scroll", ScrollTrigger.update); lenisRef.current = lenis; gsap.ticker.add(tick, false, true);
    };
    change(); preference.addEventListener("change", change);
    return () => { preference.removeEventListener("change", change); gsap.ticker.remove(tick); lenisRef.current?.destroy(); lenisRef.current = null; };
  }, []);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const mm = gsap.matchMedia();
    const settle = CustomEase.create("landing-settle", E.quart.match(/[\d.]+/g)!.join(","));
    const absorb = (progress: number) => 1 - settle(1 - progress);
    const ctx = gsap.context(() => {
      mm.add({ all: "all", desktop: "(min-width: 1000px) and (min-height: 700px)", reduced: "(prefers-reduced-motion: reduce)" }, (context) => {
        const animated = context.conditions?.desktop && !context.conditions?.reduced;
        root.classList.toggle("exhibit-animated", Boolean(animated));
        if (!animated) { setReceived(sum); return () => root.classList.remove("exhibit-animated"); }
        const stage = root.querySelector<HTMLElement>(".wallet-stage")!;
        const cards = gsap.utils.toArray<HTMLElement>(".contribution");
        const tl = gsap.timeline({ onUpdate: () => setReceived(receivedAt(tl.time())), scrollTrigger: { trigger: stage, start: "top top", end: "+=220%", pin: true, scrub: true, invalidateOnRefresh: true } });
        stageTrigger.current = tl.scrollTrigger ?? null;
        cards.forEach((card, i) => {
          const direction = i === 1 ? 1 : -1;
          const start = i * 0.22;
          tl.fromTo(card, { x: () => direction * innerWidth * 0.53, y: i === 2 ? 150 : -130, scale: 1, opacity: 1 }, {
            motionPath: () => MotionPathPlugin.rawPathToString(MotionPathPlugin.arrayToRawPath([
              { x: direction * innerWidth * 0.53, y: i === 2 ? 150 : -130 },
              { x: direction * innerWidth * 0.28, y: i === 2 ? 115 : -110 },
              { x: direction * 180, y: -25 }, { x: 0, y: 0 },
            ], { curviness: 1 })), duration: 0.32, ease: "none",
          }, start).to(card, { scale: 0.72, opacity: 0, duration: 0.075, ease: absorb }, start + 0.245);
        });
        tl.to(".wallet-result-mark", { scale: 1, opacity: 1, duration: 0.08, ease: settle }, 0.76).to({}, { duration: 0.16 }, 0.84);
        ScrollTrigger.refresh();
        return () => { stageTrigger.current = null; root.classList.remove("exhibit-animated"); };
      }, root);
    }, root);
    const fontRefresh = () => ScrollTrigger.refresh();
    document.fonts.ready.then(fontRefresh);
    return () => { mm.revert(); ctx.revert(); };
  }, []);

  const showShare = (i: number) => {
    const trigger = stageTrigger.current;
    if (!trigger) return;
    const progress = i >= 3 ? 0.9 : contributionArrival[Math.max(0, i)] + 0.01;
    const top = trigger.start + progress * (trigger.end - trigger.start);
    if (lenisRef.current) lenisRef.current.scrollTo(top, { immediate: true });
    else window.scrollTo({ top, behavior: "instant" });
  };

  return <div ref={rootRef} className={`court-showcase ${sans.className}`}>
    <a className="showcase-skip" href="#main">{c.skip}</a>
    <header className="showcase-header">
      <a className="showcase-wordmark" href="#top" aria-label="CourtPay">CourtPay<span aria-hidden="true">/</span></a>
      <nav aria-label={locale === "vi" ? "Điều hướng" : "Navigation"}>{["wallet", "features", "workflow", "story"].map((id, i) => <a key={id} href={`#${id}`}>{c.nav[i]}</a>)}</nav>
      <div className="showcase-header-actions">
        <div className="showcase-locale" aria-label={c.language}>{(["vi", "en"] as const).map((lang) => <button key={lang} onClick={() => setLocale(lang)} aria-pressed={lang === locale}>{lang.toUpperCase()}</button>)}</div>
        {user ? <div className="showcase-account"><button onClick={() => setAccountOpen(!accountOpen)} aria-expanded={accountOpen} aria-label={c.profile}><UserRound size={19} /></button>{accountOpen && <div className="showcase-account-menu" role="menu"><Link role="menuitem" href="/profile">{c.profile}</Link><button role="menuitem" onClick={() => { setAccountOpen(false); onLogout?.(); }}><LogOut size={16} />{c.logout}</button></div>}</div> : <Link className="showcase-login" href="/login">{c.login}</Link>}
        <Link className="showcase-header-cta" href={startHref}>{user ? c.app : c.start}<ArrowUpRight size={16} /></Link>
      </div>
    </header>
    <main id="main" tabIndex={-1}>
      <section className="showcase-hero" id="top">
        <div className="hero-masthead" aria-hidden="true">COURTPAY</div>
        <div className="hero-art"><Image src="/renaissance-women.png" alt="" fill priority sizes="(max-width: 760px) 100vw, 65vw" /><div className="hero-art-shade" /></div>
        <div className="showcase-hero-content">
          <h1 className={serif.className}>{c.hero.map((line, i) => <span key={i} className={i === 2 ? "hero-italic" : ""}>{line}</span>)}</h1>
          <p>{c.description}</p>
          <Link className="showcase-button peach" href={startHref}>{user ? c.app : c.start}<ArrowUpRight size={23} /></Link>
        </div>
        <a className="hero-scroll" href="#wallet"><ArrowDown size={17} />{c.scroll}</a>
      </section>

      <section className="wallet-chapter" id="wallet">
        <div className="wallet-stage">
          <div className="wallet-heading"><h2>{c.title[0]}<br /><span className={serif.className}>{c.title[1]}</span></h2><p>{c.handoffDesc}</p></div>
          <div className="wallet-exhibit">
            <div className="wallet-ground" aria-hidden="true" />
            <WalletScene />
            <div className="wallet-fallback" aria-hidden="true" />
            <div className="wallet-front">
              <div className="wallet-front-top"><span>{c.wallet}</span><Wallet size={24} strokeWidth={1.5} /></div>
              <span className="wallet-group">{c.group}</span>
              <div className="wallet-total" aria-live="polite" aria-atomic="true"><span>{c.total}</span><strong>{formatVnd(received)}</strong></div>
              <div className="wallet-meter"><i style={{ transform: `scaleX(${received / sum})` }} /></div>
              <div className="wallet-front-bottom"><span>{count}/3 {c.received}</span><span className="wallet-result-mark" aria-hidden={received < sum}><Check size={16} />{c.complete}</span></div>
            </div>
            <div className="contribution-layer" aria-hidden="true">{contributionAmounts.map((amount, i) => <div className={`contribution contribution-${i}`} key={amount}><div className="contribution-top"><span>{c.names[i]}</span><span>{String(i + 1).padStart(2, "0")}</span></div><div className="contribution-rule" /><span className="contribution-label">{c.contributions[i]}</span><strong>{formatVnd(amount)}</strong><div className="contribution-signature">CourtPay<ArrowUpRight size={22} /></div></div>)}</div>
          </div>
          <div className="wallet-caption"><span>{c.demo}</span><span>{c.group} · 8 {locale === "vi" ? "người" : "people"}</span></div>
          <div className="wallet-controls" aria-label={c.controls}><button aria-label={c.previous} onClick={() => showShare(Math.max(0, count - 2))}><ChevronLeft size={18} /></button>{contributionAmounts.map((amount, i) => <button key={amount} aria-pressed={count === i + 1} onClick={() => showShare(i)}>{c.contributions[i]}</button>)}<button onClick={() => showShare(3)} aria-label={c.overview}><ChevronRight size={18} /></button></div>
          <div className="wallet-static-shares">{contributionAmounts.map((amount, i) => <div key={amount}><span>{c.names[i]} · {c.contributions[i]}</span><strong>{formatVnd(amount)}</strong><Check size={16} /></div>)}</div>
        </div>
      </section>

      <section className="receipt-chapter" id="ai">
        <div className="receipt-copy"><h2>{c.receiptTitle[0]}<br /><span className={serif.className}>{c.receiptTitle[1]}</span></h2><p>{c.receiptDesc}</p><a className="showcase-text-link" href="#features">{c.receiptAction}<ArrowUpRight size={21} /></a></div>
        <div className="receipt-exhibit"><div className="receipt-sheet"><ScanLine size={30} strokeWidth={1.4} /><h3>{c.receipt}</h3><span>{c.date}</span><div className="receipt-items">{contributionAmounts.map((amount, i) => <div key={amount}><span>{c.contributions[i]}</span><strong>{formatVnd(amount)}</strong></div>)}</div><div className="receipt-sum"><span>{c.fullTotal}</span><strong>{formatVnd(sum)}</strong></div><p>{c.demo}</p></div><div className="split-result"><div><Check size={18} />{c.extracted}</div><p>{c.split}</p><span>{c.perPerson}</span><strong>{formatVnd(202500)}</strong><small>{c.review}</small></div><div className="receipt-stamp" aria-hidden="true">8 ×<br />202.500</div></div>
      </section>

      <section className="feature-chapter" id="features">
        <h2>{c.featuresTitle[0]}<br /><span className={serif.className}>{c.featuresTitle[1]}</span></h2>
        <div className="feature-grid">{c.features.map(([title, description], i) => <article className={`feature-row feature-${i}`} key={i}><div className="feature-copy"><h3>{title}</h3><p>{description}</p></div><div className="feature-art">
          {i === 0 && <div className="split-disc"><div className="split-disc-core"><strong>8</strong><span>{c.share}</span></div><span className="split-disc-amount">{formatVnd(202500)}</span></div>}
          {i === 1 && <div className="qr-ticket"><span>{c.qr}</span><div className="qr-code" dangerouslySetInnerHTML={{ __html: qrSvg }} /><strong>{formatVnd(202500)}</strong><small>{c.qrNote}</small></div>}
          {i === 2 && <div className="guest-ticket"><span>{c.guest}</span><UserRound size={42} strokeWidth={1.2} /><strong>Minh</strong><p>{c.guestNote}</p><div>{formatVnd(202500)}<ArrowUpRight size={21} /></div></div>}
          {i === 3 && <div className="ledger-book"><span>{c.ledger}</span><strong>CourtPay</strong><div className="ledger-lines">{["1.200.000", "360.000", "60.000"].map(n => <div key={n}><i /><span>{n}</span></div>)}</div><small>{c.ledgerNote}</small></div>}
        </div></article>)}</div>
      </section>

      <section className="workflow-chapter" id="workflow"><h2>{c.workflow}</h2><div>{c.steps.map(([title, description], i) => <article key={i}><span className={serif.className}>{i + 1}</span><h3>{title}</h3><p>{description}</p></article>)}</div></section>
      <section className="story-chapter" id="story"><div className="court-illustration" aria-hidden="true"><svg viewBox="0 0 500 340" fill="none"><path d="M100 40h300l70 260H30zM62 180h376M80 110h340M53 230h394M250 40v260M138 40l-30 260M362 40l30 260" stroke="currentColor" strokeWidth="2" /><path d="M40 172h420M40 172v55M460 172v55" stroke="#ffc5a9" strokeWidth="4" /><circle cx="330" cy="88" r="9" fill="#ffc5a9" /><path d="M330 97q-20 25-50 42" stroke="#ffc5a9" strokeDasharray="4 7" /></svg></div><div><h2 className={serif.className}>{c.origin}</h2><p>{c.originDesc}</p></div></section>
      <section className="closing-chapter"><div className="closing-wordmark" aria-hidden="true">CourtPay/</div><h2>{c.final[0]}<br /><span className={serif.className}>{c.final[1]}</span></h2><p>{c.finalDesc}</p><Link className="showcase-button peach" href={startHref}>{user ? c.app : c.start}<ArrowUpRight size={25} /></Link></section>
    </main>
    <footer className="showcase-footer"><div><a href="#top">CourtPay/</a><span>{c.footer}</span></div><small>{c.privacyDemo}</small><a href="#top" aria-label={c.back}><ArrowUp size={21} /></a></footer>
  </div>;
}
