---
name: CourtPay Public Landing
description: An editorial exhibition of shared expenses, scoped to the public landing.
colors:
  plum: "#190e1b"
  cream: "#f7e6d4"
  peach: "#ffc5a9"
  blue: "#2146bd"
  ink: "#122b43"
  paper: "#f4e8d5"
  receipt-paper: "#fff9ee"
  stage-paper: "#fff8ee"
  wallet-ink: "#421e27"
  wallet-muted: "#6b3542"
  wallet-edge: "#b95737"
  contribution-paper: "#fef4df"
  contribution-green: "#daeadd"
  contribution-blue: "#d8e4fc"
  origin-navy: "#142c43"
  origin-paper: "#eef4ef"
  hero-muted: "#ebd3c9"
  closing-muted: "#d4bfca"
typography:
  display:
    fontFamily: "Playfair Display, serif"
    fontSize: "clamp(64px,6.5vw,104px)"
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: "-.045em"
  headline:
    fontFamily: "Open Sans, sans-serif"
    fontSize: "clamp(38px,4.6vw,72px)"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-.045em"
  title:
    fontFamily: "Open Sans, sans-serif"
    fontSize: "22px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-.035em"
  body:
    fontFamily: "Open Sans, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.65
  label:
    fontFamily: "Open Sans, sans-serif"
    fontSize: "12px"
    fontWeight: 700
  button:
    fontFamily: "Open Sans, sans-serif"
    fontSize: "14px"
    fontWeight: 700
rounded:
  button: "4px"
  control: "3px"
  result: "5px"
  menu: "8px"
  guest-ticket: "12px"
  wallet-fallback: "24px"
  circle: "50%"
spacing:
  header: "18px 32px"
  button: "16px 24px"
  header-cta: "11px 16px"
  contribution: "20px 24px"
  receipt: "32px 30px 24px"
  result: "24px"
  mobile-gutter: "24px"
  chapter-gutter: "7vw"
components:
  button-primary:
    backgroundColor: "{colors.peach}"
    textColor: "{colors.plum}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    padding: "{spacing.button}"
  button-primary-hover:
    backgroundColor: "#ffdcc8"
  header-cta:
    backgroundColor: "{colors.cream}"
    textColor: "{colors.plum}"
    typography: "{typography.label}"
    rounded: "{rounded.button}"
    padding: "{spacing.header-cta}"
  contribution-card:
    backgroundColor: "{colors.contribution-paper}"
    textColor: "{colors.wallet-ink}"
    rounded: "{rounded.button}"
    padding: "{spacing.contribution}"
    width: "260px"
  receipt:
    backgroundColor: "{colors.receipt-paper}"
    textColor: "#273b48"
    padding: "{spacing.receipt}"
    width: "310px"
  split-result:
    backgroundColor: "{colors.blue}"
    textColor: "{colors.receipt-paper}"
    rounded: "{rounded.result}"
    padding: "{spacing.result}"
    width: "285px"
---

# Design System: CourtPay Public Landing

## Overview

**Creative North Star: "The Shared Wallet Exhibition"**

CourtPay's public landing presents shared money as tangible, readable objects. Deep plum and warm cream frame the original renaissance painting; a cobalt stage gives the peach wallet physical weight. Paper receipts, a split disc, a QR ticket, a guest pass and a ledger book make the product understandable without a dashboard collage.

This is an extracted design system for the `.court-showcase` public landing and its components in `frontend/components/landing/`. It does not restyle the authenticated application, which retains Outfit and its shadcn system. The direction is editorial, tactile and spacious; contribution text remains upright while the surrounding object carries the depth. The previously rejected blue radial network graphic is not a reference for future landing work.

**Key Characteristics:**

- Editorial serif emphasis paired with readable sans-serif explanations.
- Large material exhibits, open feature rows and chapter-sized color changes.
- Upright HTML money records over a genuine Three.js wallet.
- Bilingual copy, explicit demonstration labels and accessible static results.

## Colors

The palette combines dark theatrical framing, warm paper and one saturated exhibition stage. Frontmatter values are normative; secondary illustration colors remain local to their authored objects.

### Primary

- **Deep Plum:** hero, fixed navigation, closing chapter and dark text on peach actions.
- **Warm Cream:** primary text on plum and the compact header action.
- **Peach:** the main action, wallet face and workflow chapter.

### Secondary

- **Exhibition Cobalt:** shared-wallet stage and the receipt's split result.
- **Wallet Edge:** darker physical edge of the three-dimensional wallet and its CSS fallback.

### Neutral

- **Ledger Ink:** text across warm paper chapters.
- **Warm Paper / Receipt Paper / Stage Paper:** distinct chapter and object surfaces; do not collapse them into generic white.
- **Wallet Ink / Wallet Muted:** readable amount and metadata layers on peach.
- **Contribution Paper / Contribution Green / Contribution Blue:** the three arriving shares.
- **Origin Navy / Origin Paper:** badminton origin chapter.
- **Hero Muted / Closing Muted:** supporting copy on plum.

**The Chapter Contrast Rule.** Keep each chapter's foreground and background pairing intact; color changes establish the exhibition's rhythm.

## Typography

**Display Font:** Playfair Display, loaded with Latin and Vietnamese subsets at weights 600 and 700.
**Body Font:** Open Sans, loaded with Latin and Vietnamese subsets at weights 400, 600 and 700.
**Masthead Font:** Georgia with a serif fallback, used only for the faint oversized hero word.

The serif brings the editorial emphasis. Sans-serif titles, actions, amounts and explanatory copy keep the financial examples clear. Playfair is applied to selected italic headline lines and the origin heading rather than all headings. The frontmatter records CSS roles; Next's generated font-family identifiers are implementation details.

### Hierarchy

- **Display:** the three-line hero; desktop uses the frontmatter scale, the intermediate layout uses (76px), and mobile uses (clamp(58px,13vw,80px)) with line height (1.06).
- **Headline:** receipt and feature chapter headings; italic lines use Playfair (600). Mobile sets these headings to (38px).
- **Title:** feature names; intermediate layout uses (25px), mobile (20px).
- **Body:** the landing base; hero copy uses line height (1.9), receipt copy (1.95). Mobile hero and receipt copy use (13px).
- **Label:** navigation, compact actions and contribution metadata. Smaller object annotations intentionally have their own observed sizes.
- **Amounts:** Open Sans, bold, negative tracking; monetary values use tabular numerals through the shared strong-element rule and are formatted with `formatVnd()`.

**The Upright Record Rule.** Contribution cards travel on curved paths without rotation. Keep their names, expense labels and amounts upright.

## Layout

The landing uses full-width color chapters, with hero gutters (5vw), most content chapter gutters (7vw) and mobile gutters (24px). The fixed header uses the frontmatter padding, narrows at (1100px), and becomes (12px 18px) at (760px). Anchor sections reserve (80px) above their target.

The desktop hero is a right-aligned text column over a left-grounded painting: content width (46%) with maximum (570px), art width (66%), and a viewport-height section bounded by (800px) and (1100px). Mobile aligns text left, expands art to full width below it, and keeps a minimum hero height (780px). Preserve the actual VI and EN line lengths rather than resizing text from a screenshot alone.

Receipt and origin sections use two columns; the feature list uses two columns of open rows with internal text/object pairs. At (1100px), feature rows stack their internal pair. At (760px), the list becomes one column and restores side-by-side text/object rows. At (380px), those rows stack again. The three-step workflow becomes a vertical list on mobile. Wide viewports of at most (800px) height use a shorter hero minimum (720px), a (76px) hero heading and tighter wallet spacing.

The pinned wallet sequence runs only at widths of at least (1000px), heights of at least (700px), and without reduced motion. Otherwise the stage has natural height, displays the complete (1,620,000 VND) example total and shows all three contributions in a static list. Desktop static exhibits use (470px) height; mobile uses (340px). The smaller-height viewport is a deliberate static experience.

## Elevation & Depth

Depth belongs to exhibited objects rather than every container. The hero uses layered painting, tonal shading and a faint masthead. The wallet uses Three.js extruded geometry, bevels, a clasp, peach physical material, a darker edge and directional lighting, while the labels remain HTML. Its restrained pointer response stops under reduced motion and rendering is suspended when offscreen.

### Shadow Vocabulary

- **Contribution:** `0 16px 28px #10296742` gives moving records a paper-like lift.
- **Receipt:** `8px 24px 40px #8e76592b` places the clipped sheet above warm paper.
- **Split result:** `0 18px 35px #253b6833` separates the blue answer from the receipt.
- **Account menu:** `0 12px 28px #0004` provides ordinary navigation elevation.
- **Wallet fallback:** `14px 14px 0 #b95737,20px 30px 35px #10286866` retains material depth when the canvas is unavailable.

**The Readable Depth Rule.** Let the object carry perspective; keep the wallet total as readable HTML. WebGL initialization failure or context loss reveals the CSS wallet behind the same content. This render fallback is independent of the static layout condition.

## Shapes

Actions and contribution cards have small, quiet corners. The wallet is more rounded; the guest pass has its own softer silhouette. Circles belong to the split disc, receipt stamp, active locale control and back-to-top control. The receipt has a zigzag clipped lower edge. The ledger uses asymmetric spine/book corners. These shapes identify objects, not a universal card treatment.

The receipt and feature objects may be tilted; arriving contribution cards stay upright. The feature rows are open, separated by fine rules rather than enclosed in generic panels.

## Components

### Buttons

Confident, compact actions use peach with plum text and the frontmatter shape/padding. The full-size action has minimum height (58px), reducing to (54px) on mobile. Hover lightens the fill and moves it upward (2px); active returns it to rest. Reduced motion removes the transform. All landing focus-visible elements receive a current-color outline (3px) with offset (5px).

The header action uses cream, minimum height (44px), and is hidden at mobile widths. The main hero action remains the registration or authenticated-entry path. Text links use a fine current-color underline and an arrow.

### Navigation

The fixed plum header contains the wordmark, section links, locale toggles and auth actions. Section links use opacity (.85), becoming fully opaque on hover. The selected locale is a cream circle with plum lettering and `aria-pressed`. Mobile hides section navigation and the header CTA; sign-in or account access remains available. Account actions use the cream menu surface. Authenticated entry points to `/init`; unauthenticated entry points to `/register`, with sign-in at `/login`.

The landing renders Vietnamese on the server and the initial client snapshot, then adopts the preferred locale after hydration. The homepage shows the shared auth loader only after hydration while auth is loading. These landing guards preserve the application's existing locale and theme providers; they do not define new global provider behavior.

### Cards / Containers

Contribution cards use the three paper colors, shared geometry and the contribution shadow. Their arrival updates the total only at established timeline thresholds. Wallet controls offer direct jumps to contribution/result states on the animated layout.

The receipt and blue split result are authored objects, with the result explaining an equal split for eight people and a reviewed extraction. Feature objects are the segmented split disc, QR ticket, guest pass and ledger book. They retain their distinct materials and silhouettes.

### Wallet exhibit and motion

Lenis exists only while the landing component is mounted and is destroyed on cleanup. It smooths wheel input with lerp (.085), leaves touch synchronization off, offsets anchors by (-80px), and bypasses menus/dialogs. Reduced motion destroys it. The desktop GSAP sequence pins for (+220%) scroll distance and scrubs contribution arrivals; motion does not gate access to the final result on static layouts.

Card travel stays linear against scroll progress. Card absorption and the completion mark use the shared quart curve (`cubic-bezier(0.25, 1, 0.5, 1)`): the landing parses its numeric control points into GSAP CustomEase, reversing that function for absorption. Absorption lasts (.075) timeline units at scale (.72); the completion mark settles over (.08) timeline units.

The QR ticket encodes `https://courtpay.example/demo/minh`, a reserved demonstration destination. It is not a live payment instruction. Amounts, people and receipt details are explicitly illustrative in both languages. No landing-specific inputs are implemented, so this document defines no new form-field style.

## Do's and Don'ts

### Do:

- **Do** scope this visual world to the public landing; preserve the authenticated Outfit/shadcn application.
- **Do** keep contribution records upright and the total readable as HTML.
- **Do** preserve bilingual fonts, copy, financial formatting and demonstration labels.
- **Do** retain the full static result for mobile, short viewports and reduced motion.
- **Do** use material depth for authored objects and open ruled rows for the feature explanations.

### Don't:

- **Don't** restore the rejected blue radial network graphic.
- **Don't** make WebGL or the animated sequence the only way to read the example.
- **Don't** use the demonstration QR as a real payment destination.
- **Don't** invent customer counts, testimonials, financial guarantees or automatic bank settlement.
- **Don't** turn the showcase palette into a global replacement for application tokens.

<!-- Extraction: frontend/components/landing/showcase.css; LandingView.tsx; WalletScene.tsx; showcase-copy.ts; use-landing-hydrated.ts; frontend/app/page.tsx; frontend/lib/motion/tokens.ts; frontend/lib/motion/easings.ts. Context: PRODUCT.md; frontend/design_plan/showcase_direction.md; frontend/app/layout.tsx; frontend/app/globals.css; frontend/lib/locale-context.tsx; frontend/lib/theme-context.tsx. This document records implementation, not build or visual-review certification. -->
