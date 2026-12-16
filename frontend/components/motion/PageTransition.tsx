"use client";

// Navigation transitions are intentionally a no-op.
//
// Every page/shell surface already reveals its own content, and a GSAP
// transform/opacity tween on the whole routed subtree forced a full-page
// composite on each navigation (including over the Duo glass backdrop) and
// read as the page mounting twice: the route swap faded in, then the page's
// own reveal ran. Keeping a stable wrapper lets callers compose both the
// authenticated shell and the share portal without a second animation pass.
export function PageTransition({ children }: { children: React.ReactNode }) {
  return <div>{children}</div>;
}
