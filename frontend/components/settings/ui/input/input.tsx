import * as React from "react"
import { cn } from "@/components/parts/helpers/utils"

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>

const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type, autoComplete, spellCheck, ...props }, ref) => {
    // A password manager that offers to fill an email or a one-time code
    // is worse than no offer at all, so those fields opt out by default.
    // `spellCheck` is off for anything a machine wrote (emails, codes).
    const resolvedAutoComplete =
      autoComplete ?? (type === "email" ? "email" : type === "password" ? "current-password" : "off")
    const resolvedSpellCheck =
      spellCheck ?? (type === "email" || type === "password" || type === "tel" ? false : undefined)

    return (
      <input
        type={type}
        autoComplete={resolvedAutoComplete}
        spellCheck={resolvedSpellCheck}
        className={cn(
          "flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40",
          className
        )}
        ref={ref}
        {...props}
      />
    )
  }
)
Input.displayName = "Input"

export { Input }
