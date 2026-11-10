import Image from "next/image";
import { cn } from "@/components/parts/helpers/utils";

interface BrandMarkProps {
  /** Square canvas size in CSS pixels. */
  size?: number;
  className?: string;
  /** Load eagerly for above-the-fold marks (auth, landing, sidebar). */
  priority?: boolean;
}

/**
 * The CourtPay wallet mark. The artwork is already transparent around the
 * wallet and inside its highlights, so it sits directly on light and dark
 * surfaces without a background tile.
 */
export function BrandMark({
  size = 40,
  className,
  priority = false,
}: BrandMarkProps) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center",
        className,
      )}
      style={{ width: size, height: size }}
    >
      <Image
        src="/logo-mark.png"
        alt="CourtPay"
        width={size}
        height={size}
        priority={priority}
        className="h-full w-full object-contain"
      />
    </span>
  );
}
