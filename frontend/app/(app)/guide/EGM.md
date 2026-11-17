# Guide

## Overview

The product guide at `/guide`. It is the in-app walkthrough of how CourtPay
works: five onboarding steps, a feature highlight panel, deep dives into the
AI assistant and the SePay payment flow, and a Mermaid diagram of the
cash-out lifecycle. It is the reference a member reads before their first
session.

## Interface

- `GuidePage` — default export; renders the shared `PageHero`, owns the GSAP
  choreography and the two memoised content collections.
- `Mermaid` — lazily imported child (`@/components/Mermaid`) that renders the
  cash-out flow diagram.
- `steps` — the five onboarding steps, each with a title, description, icon,
  colours, and tips. Memoised on `t`.
- `features` — the three feature highlights (AI, recurring expenses, audit
  log). Memoised on `t`.
- `containerRef` — ref to the page root, used to scope the GSAP animation.

## Invariants

- Every user-facing string comes from `useLocale()`. The step and feature
  collections are rebuilt when the translator changes, so a locale switch
  re-labels the cards.
- The whole animation setup — including the icon float — is skipped when
  the reader asked for reduced motion. The cleanup is registered inside
  `whenMotionAllowed`.
- The page hero and cards use the shared `PageHero` and compact card scale;
  there is no pointer parallax or magnetic button.
- Mermaid loads on demand with `ssr: false` and a skeleton placeholder; it is
  roughly 250KB min+gzip and lives below the fold.
- The page is read-only. It issues no network calls of its own.

## Side Effects

- Mutates the DOM through GSAP (transforms on `.step-card` and `.step-icon`).
- The `Mermaid` child renders the diagram client-side.

## Verification

- Run: `cd frontend && bun test`
