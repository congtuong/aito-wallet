# Landing

## Overview
The public landing page. It is the marketing surface of the application: a
scroll-driven narrative with a hero, a beer-clink scene, a chat handoff panel,
proof chapters, and a confetti cannon for the sign-up celebration.

## Interface
- `LandingView` — the page component; props `{ user?, onLogout? }`.
- `LandingChapters` — the proof chapters; exports `ProofChapter`, and the
  sample data `proofCosts`, `proofBill`, `proofMembers`.
- `HeroSpeechBubble` — the hero's speech bubble; props `{ className? }`.
- `HandoffChatPanel` — the "hand off to the group chat" panel; props
  `{ className? }`.
- `BeerClinkScene` — the animated beer-clink scene; props `{ className? }`.
- `ConfettiCannonController` — the handle returned by the confetti factory.
- `createConfettiCannon(...)` — creates the confetti cannon controller.
- `LandingAnimationRefs` — the element refs the landing animation controller
  drives.
- `createHeroParallaxHandler(...)` — the pointer/scroll parallax handler of the
  hero.
- `runLandingAnimations(...)` — runs the landing entrance animations.
- `LandingTranslator` — the translator function type used by the landing.
- Subdirectory: [Parts](./parts/EGM.md) — the page's section components.

CSS modules: `BeerClinkScene.module.css`, `HandoffChatPanel.module.css`,
`LandingChapters.module.css`.

## Invariants
- The landing page's scroll choreography lives inline in `LandingView.tsx`,
  which drives the sections by class-name selector. The section components under
  `landing/parts/` start no timeline of their own. `landing-animations.ts` still
  exports the `runLandingAnimations` / `createHeroParallaxHandler` helpers, but
  nothing calls them today — they are a dormant controller, not the live source
  of choreography.
- The page honours the reduced-motion preference where it starts its own
  motion: the Lenis smooth-scroll loop and the matchMedia-driven entrance
  timelines are skipped when the reader asked for reduced motion. The section
  components under `landing/parts/` hold no timeline of their own, so they add
  nothing to animate.
- The chapters' sample data (`proofCosts`, `proofBill`, `proofMembers`) is the
  single source for the proof section's content; a section must not embed a
  parallel copy.
- The confetti cannon is created once and fired on demand through its
  controller; it must not be re-created per render.
- The landing translator is threaded through the sections so the page's copy
  stays translatable.

## Side Effects
- The landing view runs GSAP timelines and a pointer/scroll parallax handler
  for the hero, and reverts them on unmount.
- The confetti cannon draws its particles onto a `<canvas>` element with
  `requestAnimationFrame`; it creates and removes no DOM nodes.
- The view receives the signed-in user and a logout callback as props; the page
  (`app/page.tsx`) reads them from the auth context and passes them down.
- The view makes no network calls of its own; the embedded handoff chat panel
  is a static mock.

## Verification
- Run: `cd frontend && bun test`
