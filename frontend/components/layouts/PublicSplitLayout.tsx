import type { ReactNode } from "react";

interface Props {
  /** Short uppercase eyebrow label rendered above the heading (e.g. "Badminton Management"). */
  eyebrow: ReactNode;
  /** Large serif heading. Renders as the page hero. */
  heading: ReactNode;
  /** Supporting paragraph under the heading. */
  body?: ReactNode;
  /** Optional footer pinned to the bottom of the aside (e.g. tenant name). */
  footer?: ReactNode;
  /**
   * The right-hand panel content. The layout constrains the width via
   * `max-w-md` and centers vertically at the `lg` breakpoint.
   */
  children: ReactNode;
  /** Optional className for the right-hand content wrapper. Lets callers
   *  replace the default Card chrome when the child already supplies its
   *  own (e.g. the share landing wraps a single Button, not a Card). */
  contentClassName?: string;
}

// Shared chrome for the public / onboarding split surfaces — share landing,
// share PIN, and telegram-link. Two-column grid: brand aside on the left,
// interactive content on the right. The layout is identical across pages so
// the per-page files only own the actual content. Eliminates the duplicated
// `grid lg:grid-cols-[…]` markup that lived in three places.
export function PublicSplitLayout({
  eyebrow,
  heading,
  body,
  footer,
  children,
  contentClassName,
}: Props) {
  return (
    <div className="min-h-screen bg-background selection:bg-primary/10">
      <div className="grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] min-h-screen">
        <aside className="relative bg-primary/5 border-b lg:border-b-0 lg:border-r border-primary/10 px-6 py-8 lg:px-12 lg:py-16 flex flex-col justify-between gap-10">
          <div>
            <p className="inline-block px-3 py-1 rounded-full bg-primary/10 border border-primary/15 text-[11px] font-bold tracking-[0.18em] uppercase text-primary">
              {eyebrow}
            </p>
            <h1 className="mt-6 text-4xl lg:text-6xl font-serif font-black tracking-tighter leading-[0.95]">
              {heading}
            </h1>
            {body ? (
              <p className="mt-4 text-muted-foreground text-base lg:text-lg max-w-md leading-relaxed">
                {body}
              </p>
            ) : null}
          </div>
          {footer ? (
            <div className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground truncate">
              {footer}
            </div>
          ) : null}
        </aside>

        <main className="px-6 py-8 lg:px-12 lg:py-16 flex items-start lg:items-center justify-center">
          <div className={`w-full max-w-md ${contentClassName ?? ""}`}>
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}