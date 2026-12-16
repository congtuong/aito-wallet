"use client";
import Link from "next/link";

interface Props {
  title: string;
  body?: string;
  primaryCta?:
    | { label: string; href: string; onClick?: never }
    | { label: string; onClick: () => void; href?: never };
  secondaryCta?: { label: string; href: string };
  icon?: React.ReactNode;
}

// motion-craft §8: no opacity:0 base. CTA buttons stay visible without JS.
export function EmptyState({
  title,
  body,
  primaryCta,
  secondaryCta,
  icon,
}: Props) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-6 text-center space-y-3 border border-dashed rounded-md bg-muted/20">
      {icon && <div className="text-muted-foreground">{icon}</div>}
      <h3 className="text-sm font-semibold">{title}</h3>
      {body && (
        <p className="text-xs text-muted-foreground max-w-sm">{body}</p>
      )}
      <div className="flex gap-2 pt-2 flex-wrap justify-center">
        {primaryCta &&
          (primaryCta.href ? (
            <Link
              href={primaryCta.href}
              className="px-3 py-1.5 text-xs font-medium bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors"
            >
              {primaryCta.label}
            </Link>
          ) : (
            <button
              type="button"
              onClick={primaryCta.onClick}
              className="px-3 py-1.5 text-xs font-medium bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors"
            >
              {primaryCta.label}
            </button>
          ))}
        {secondaryCta && (
          <Link
            href={secondaryCta.href}
            className="px-3 py-1.5 text-xs font-medium border rounded-md hover:bg-muted transition-colors"
          >
            {secondaryCta.label}
          </Link>
        )}
      </div>
    </div>
  );
}
