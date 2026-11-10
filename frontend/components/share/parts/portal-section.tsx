import type { ReactNode } from "react";

export function PortalSection({
  title,
  empty,
  isEmpty,
  action,
  children,
}: {
  title: string;
  empty: string;
  isEmpty: boolean;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="duo-glass mt-4 rounded-[var(--duo-radius)]">
      <div className="flex items-center justify-between gap-3 border-b border-border/60 px-4 py-3">
        <h2 className="text-xs font-medium text-muted-foreground">{title}</h2>
        {action}
      </div>
      <div className="divide-y divide-border/50 px-4">
        {isEmpty ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {empty}
          </p>
        ) : (
          children
        )}
      </div>
    </section>
  );
}
