# Landing Parts

## Overview
The section components of the public landing page. Each part owns one section
of the single-page experience, and the parent `LandingView` composes them into
the scrolling narrative.

## Interface
- `LandingHero` — the hero section.
- `LandingNavbar` — the top navigation bar.
- `LandingScrollIndicator` — the scroll-down affordance.
- `LandingHowItWorksSection` — the "how it works" chapter.
- `LandingBentoSection` — the feature bento grid.
- `LandingAiSection` — the AI feature section.
- `LandingMockupSection` — the product mockup section.
- `LandingFooter` — the footer.

## Invariants
- Each part is a self-contained section: it renders one region of the page and
  owns its own content, never the page's scroll or layout order.
- The section order is decided by the parent `LandingView`; a part must not
  position itself absolutely against a sibling.
- The parts are presentational and receive their copy as props or through the
  landing translator, so the page's text stays translatable.
- The parts hold no animation of their own: they expose no animation refs and
  start no timeline. The page animates them by class-name selector, and honours
  the reduced-motion preference where it starts its own motion — see
  `../EGM.md`.

## Side Effects
- The sections do not register element refs with an animation controller and
  start no independent global timeline; the parent page drives their DOM
  directly.
- No network calls and no storage writes beyond what the parent performs.

## Verification
- Run: `cd frontend && bun test`
