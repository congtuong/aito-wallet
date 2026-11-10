import { cn } from "@/components/parts/helpers/utils";

interface BrandWordmarkProps {
  className?: string;
}

/**
 * The CourtPay wordmark: "Court" in the logo's deep forest green and "Pay"
 * in its bright mint. The dark half flips to a light tint in dark mode so the
 * wordmark stays legible without changing the accent.
 */
export function BrandWordmark({ className }: BrandWordmarkProps) {
  return (
    <span className={cn("font-bold tracking-tight", className)}>
      <span className="text-[#024128] dark:text-[#D1FAE5]">Court</span>
      <span className="text-[#1BD37D]">Pay</span>
    </span>
  );
}
