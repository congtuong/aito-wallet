import { cn } from "@/components/parts/helpers/utils";

export type MemberInitialAvatarSize = "sm" | "md" | "lg";

const SIZE_CLASSES: Record<MemberInitialAvatarSize, string> = {
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-12 w-12 text-base",
};

export interface MemberInitialAvatarProps {
  name?: string | null;
  size?: MemberInitialAvatarSize;
  className?: string;
}

/**
 * Tiny initial-circle avatar. Used in member lists, event voter stacks, and
 * the portal header dropdowns. Empty / whitespace names fall back to "?".
 */
export function MemberInitialAvatar({
  name,
  size = "md",
  className,
}: MemberInitialAvatarProps) {
  const initial =
    (name ?? "?").trim().charAt(0).toUpperCase() || "?";
  return (
    <div
      aria-hidden
      className={cn(
        "inline-flex items-center justify-center rounded-full bg-primary/10 text-primary font-bold border border-primary/15 shrink-0 select-none",
        SIZE_CLASSES[size],
        className,
      )}
    >
      {initial}
    </div>
  );
}
