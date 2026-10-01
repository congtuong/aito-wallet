# CourtPay showcase — validation

2026-10-01. User-authorized replacement visual world; see showcase_direction.md and DESIGN.md. Earlier refinement topology/flip/snap requirements are superseded: static upright HTML cards and a physical Three.js shared wallet replace the translucent flip and radial network. Natural vertical feature flow replaces horizontal showcase.

## Verified implementation

- Original painting / plum hero, cobalt wallet, receipt extraction example, splitting / QR / guest / ledger exhibits, three real workflow steps, badminton origin, closing CTA.
- VI/EN complete scene keys; labelled demo amounts/QR, no invented social proof or automatic bank settlement.
- Desktop >=1000x700: upright cards, contribution total after each arrival (1.2m, 1.56m, 1.62m), exact reverse states, accessible scene buttons; Lenis lerp .085, no snap, native touch.
- Smaller screens and reduced motion: static complete total and all three contributions; no pinned empty region.
- Real Three.js bevel/clasp/resting orientation; demand rendering, capped pixel ratio, offscreen pause, disposal; CSS wallet fallback when WebGL unavailable or lost.
- Registration/sign-in/app/profile routes preserved. Mocked auth menu/logout verified at390 and360 in VI/EN; token removed and sign-in visible afterwards. Live locale switch retains fixed header (top0 after scrolling1500px).

## Evidence

Playwright Chromium / Firefox / WebKit each passed:1440x900 VI arrival+reverse+buttons;390x844 VI,360x640 EN,1440x900 reduced EN,844x390 landscape VI; no horizontal overflow or page errors. Chromium --disable-webgl passed the same five cases with visible CSS fallback. Additional1280x720,768x1024 and desktopEN captures verified earlier.

Fresh independent Impeccable finish review: ship after four resolved fixes (mobile sign-in, visible resting wallet depth, remove arbitrary feature numbering, opaque header), and refreshed VI mobile hero evidence. Screenshots remain local in .impeccable/review; source scripts in .git are development verification, not runtime code.

Bun tests:151 passed,0failed. Production Next build passed after final visual changes. Scoped landing lint clean; full frontend lint0errors,55existing warnings outside changed landing. TypeScript passed after aligning CopilotKit package versions and Agno with compatible clients; npm and Bun lockfiles synchronized (Bun1.3.12 lock-only).

Hero raster retained from baseline355d462; origin embedded as PNG metadata, provenance scan1 raster0missing. No generated rasters. No backend contract changes.

## Remaining delivery gate

Latest origin/main ff75758 contains newer application work. Branch integration and PR update must preserve that shared code before final delivery. No backend/full-stack payment execution was claimed by these landing checks.
