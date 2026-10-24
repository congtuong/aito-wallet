import * as React from "react"

import { cn } from "@/components/parts/helpers/utils"
import { Input, type InputProps } from "@/components/settings/ui/input"

export interface PinInputProps
  extends Omit<
    InputProps,
    "type" | "inputMode" | "pattern" | "maxLength" | "value" | "onChange"
  > {
  value: string
  onValueChange: (value: string) => void
  /** Number of digits expected. Defaults to 6 (current global PIN length). */
  length?: number
}

export const PinInput = React.forwardRef<HTMLInputElement, PinInputProps>(
  ({ className, value, onValueChange, length = 6, ...props }, ref) => {
    return (
      <Input
        {...props}
        ref={ref}
        type="password"
        inputMode="numeric"
        pattern="[0-9]*"
        maxLength={length}
        value={value}
        onChange={(e) =>
          onValueChange(e.target.value.replace(/\D/g, "").slice(0, length))
        }
        className={cn(className)}
      />
    )
  },
)

PinInput.displayName = "PinInput"
