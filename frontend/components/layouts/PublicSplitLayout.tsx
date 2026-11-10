import type { ReactNode } from "react";

interface Props {
  /** Short label rendered above the heading (e.g. "Badminton Management"). */
  eyebrow: ReactNode;
  /** Large heading. Renders as the page hero. */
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
// share PIN, and telegram-link. Two floating panels in the Duo material
// language: a glass brand panel on the left and the interactive content on
// the right. The layout is identical across pages so the per-page files only
// own the actual content.
export function PublicSplitLayout({
  eyebrow,
  heading,
  body,
  footer,
  children,
  contentClassName,
}: Props) {
  return (
    <div className="min-h-screen bg-background p-3 selection:bg-primary/10 lg:p-5">
      <div className="mx-auto grid min-h-[calc(100vh-1.5rem)] w-full max-w-7xl gap-3 lg:min-h-[calc(100vh-2.5rem)] lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:gap-5">
        <aside className="duo-glass relative flex flex-col justify-between gap-10 overflow-hidden rounded-[var(--duo-radius)] px-6 py-8 lg:px-10 lg:py-14">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-primary/20 blur-3xl"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -bottom-24 -left-16 h-64 w-64 rounded-full bg-[var(--orb-emerald)]/30 blur-3xl"
          />
          <div className="relative z-10">
            <p className="inline-flex items-center rounded-full bg-primary/10 px-3 py-1 text-xs font-medium text-primary ring-1 ring-inset ring-primary/15">
              {eyebrow}
            </p>
            <h1 className="mt-6 text-4xl font-black leading-[0.95] tracking-tighter lg:text-6xl">
              {heading}
            </h1>
            {body ? (
              <p className="mt-4 max-w-md text-base leading-relaxed text-muted-foreground lg:text-lg">
                {body}
              </p>
            ) : null}
          </div>
          {footer ? (
            <div className="relative z-10 truncate text-xs font-medium text-muted-foreground">
              {footer}
            </div>
          ) : null}
        </aside>

        <main className="flex items-center justify-center px-1 py-6 lg:px-6 lg:py-14">
          <div className={`w-full max-w-md ${contentClassName ?? ""}`}>
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
