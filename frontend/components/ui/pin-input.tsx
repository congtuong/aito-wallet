import * as React from "react"

import { cn } from "@/lib/utils"
import { Input, type InputProps } from "@/components/ui/input"

export interface PinInputProps
  extends Omit<
    InputProps,
    "type" | "inputMode" | "pattern" | "maxLength" | "value" | "onChange"
  > {
  value: string
  onValueChange: (value: string) => void
}

export const PinInput = React.forwardRef<HTMLInputElement, PinInputProps>(
  ({ className, value, onValueChange, ...props }, ref) => {
    return (
      <Input
        {...props}
        ref={ref}
        type="password"
        inputMode="numeric"
        pattern="[0-9]*"
        maxLength={4}
        value={value}
        onChange={(e) => onValueChange(e.target.value.replace(/\D/g, "").slice(0, 4))}
        className={cn(className)}
      />
    )
  },
)

PinInput.displayName = "PinInput"
