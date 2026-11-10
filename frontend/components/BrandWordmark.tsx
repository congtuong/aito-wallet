import { cn } from "@/components/parts/helpers/utils";

interface BrandWordmarkProps {
  className?: string;
  /**
   * Follow the landing topbar's section theme instead of the fixed brand
   * palette. `Court` uses `--topbar-brand`; `Pay` uses `--topbar-pay`, which
   * darkens on light sections so the mint stays readable.
   */
  adaptive?: boolean;
}

/**
 * The CourtPay wordmark: "Court" in the logo's deep forest green and "Pay"
 * in its bright mint. The dark half flips to a light tint in dark mode so the
 * wordmark stays legible without changing the accent.
 */
export function BrandWordmark({ className, adaptive = false }: BrandWordmarkProps) {
  return (
    <span className={cn("font-bold tracking-tight", className)}>
      <span
        className={
          adaptive
            ? "text-[var(--topbar-brand)]"
            : "text-[#024128] dark:text-[#D1FAE5]"
        }
      >
        Court
      </span>
      <span
        className={
          adaptive
            ? "text-[var(--topbar-pay,#1BD37D)]"
            : "text-[#1BD37D]"
        }
      >
        Pay
      </span>
    </span>
  );
}
