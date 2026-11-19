import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/components/parts/helpers/utils"

const badgeVariants = cva(
  // `whitespace-nowrap` + `leading-none`: a status label is one token, never a
  // wrapped paragraph. Without it a long label (vi "Đã trả một phần") wraps
  // inside a compact `h-4` pill and the text spills outside the border.
  "inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-primary text-primary-foreground hover:bg-primary/80",
        secondary:
          "border-transparent bg-secondary text-secondary-foreground hover:bg-secondary/80",
        destructive:
          "border-transparent bg-destructive text-destructive-foreground hover:bg-destructive/80",
        outline: "text-foreground",
        // W1 design system: semantic status badges.
        success:
          "border-transparent bg-emerald-500/15 text-emerald-700 dark:bg-emerald-400/20 dark:text-emerald-300",
        warning:
          "border-transparent bg-[oklch(0.85_0.15_80)]/20 text-[oklch(0.55_0.15_70)] dark:bg-[oklch(0.4_0.15_70)]/30 dark:text-[oklch(0.85_0.18_85)]",
        info: "border-transparent bg-primary/10 text-primary dark:bg-primary/15",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  )
}

export { Badge, badgeVariants }
