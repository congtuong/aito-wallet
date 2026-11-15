import type { ReactNode } from "react";

import { cn } from "@/components/parts/helpers/utils";

interface PageHeroProps {
  title: string;
  subtitle?: string;
  eyebrow?: string;
  icon?: ReactNode;
  actions?: ReactNode;
  className?: string;
  children?: ReactNode;
}

/**
 * Shared page hero for every authenticated workspace page.
 *
 * One surface, one rhythm: title block on the left, actions on the right.
 * The emerald wash is decorative and never changes the page's reading order.
 */
export function PageHero({
  title,
  subtitle,
  eyebrow,
  icon,
  actions,
  className,
  children,
}: PageHeroProps) {
  return (
    <section
      className={cn(
        "relative overflow-hidden rounded-2xl border border-border/70 bg-gradient-to-br from-primary/[0.08] via-card to-card p-5 md:p-6",
        className,
      )}
    >
      <div className="pointer-events-none absolute -right-20 -top-24 h-56 w-56 rounded-full bg-primary/10 blur-3xl" />
      <div className="relative flex flex-col gap-4 md:flex-row md:flex-wrap md:items-end md:justify-between">
        <div className="flex min-w-0 items-start gap-3 md:min-w-[18rem] md:flex-1">
          {icon && (
            <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              {icon}
            </span>
          )}
          <div className="min-w-0 space-y-1">
            {eyebrow && (
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary">
                {eyebrow}
              </p>
            )}
            <h1 className="text-2xl font-semibold tracking-tight text-foreground md:text-3xl">
              {title}
            </h1>
            {subtitle && (
              <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
                {subtitle}
              </p>
            )}
          </div>
        </div>

        {actions && (
          <div className="flex shrink-0 flex-wrap items-center gap-2 md:ml-auto">
            {actions}
          </div>
        )}
      </div>
      {children && <div className="relative mt-4">{children}</div>}
    </section>
  );
}
