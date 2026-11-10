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
 * The CourtPay wallet mark. The PNG has transparent padding around the
 * artwork; the white backing keeps the dark outline readable on both the
 * luminous light canvas and dark mode surfaces.
 */
export function BrandMark({
  size = 40,
  className,
  priority = false,
}: BrandMarkProps) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center overflow-hidden rounded-xl bg-white shadow-sm",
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
