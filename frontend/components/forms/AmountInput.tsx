"use client";
import { Input } from "@/components/settings/ui/input";
import { cn } from "@/components/parts/helpers/utils";

interface Props {
  value: number;
  onChange: (n: number) => void;
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
  disabled?: boolean;
}

// Integer VND input. Uses native number input + inputMode=numeric for mobile.
// On change: convert to integer (VND is whole-dong) before emitting.
export function AmountInput({
  value,
  onChange,
  placeholder,
  className,
  autoFocus,
  disabled,
}: Props) {
  return (
    <Input
      type="number"
      inputMode="numeric"
      min={0}
      step={1000}
      value={Number.isFinite(value) ? value : 0}
      onChange={(e) => {
        const raw = e.target.value;
        const n = raw === "" ? 0 : Math.max(0, Math.floor(Number(raw)));
        onChange(Number.isFinite(n) ? n : 0);
      }}
      placeholder={placeholder}
      autoFocus={autoFocus}
      disabled={disabled}
      className={cn("font-semibold tabular-nums", className)}
    />
  );
}
