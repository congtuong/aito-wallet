"use client";

import * as React from "react";
import { cn } from "@/components/parts/helpers/utils";

export interface OtpInputProps {
  /** Current value (digits only, max length). */
  value: string;
  /** Called with the new value whenever a digit changes. */
  onChange: (value: string) => void;
  /** Number of cells. Defaults to 6 — current global PIN/OTP length. */
  length?: number;
  /** Optional callback fired once all cells are filled. */
  onComplete?: (value: string) => void;
  /** Disable all cells (during submit, lockout, etc.). */
  disabled?: boolean;
  /** Class applied to the wrapping flex container. */
  className?: string;
  /** Class applied to each individual cell input. */
  cellClassName?: string;
  /** aria-label for the wrapping group (read by screen readers). */
  ariaLabel?: string;
  /** Test hook root id for queries like `screen.getByTestId(...)`. */
  "data-testid"?: string;
}

/**
 * One-time-code / PIN entry as a row of single-cell inputs.
 *
 * - Auto-advances focus on digit entry.
 * - Backspace on an empty cell jumps to the previous cell and clears it.
 * - Pasting a string with non-digits (e.g. "123 456") fills the cells in order.
 * - Left/Right arrow keys move the caret between cells.
 *
 * The component is fully controlled: pass ``value`` + ``onChange`` and we
 * never store the digits locally. ``onComplete`` fires after the last cell
 * is filled so callers can auto-submit without reading the value.
 */
export function OtpInput({
  value,
  onChange,
  length = 6,
  onComplete,
  disabled,
  className,
  cellClassName,
  ariaLabel = "One-time code",
  "data-testid": testId,
}: OtpInputProps) {
  const cells = Array.from({ length }, (_, i) => value[i] ?? "");
  const inputsRef = React.useRef<Array<HTMLInputElement | null>>([]);

  const setCell = React.useCallback(
    (idx: number, raw: string) => {
      const digits = raw.replace(/\D/g, "");
      const next = value.padEnd(length, "").split("");
      if (digits.length === 0) {
        next[idx] = "";
      } else {
        // Paste / multi-character input — distribute across cells starting
        // at the active index. This is what makes "paste OTP from SMS" work.
        for (let i = 0; i < digits.length; i += 1) {
          const targetIdx = idx + i;
          if (targetIdx >= length) break;
          next[targetIdx] = digits[i];
        }
      }
      const joined = next.join("").replace(/ /g, "").slice(0, length);
      onChange(joined);
      if (joined.length === length) onComplete?.(joined);
    },
    [length, onChange, onComplete, value],
  );

  const focusCell = React.useCallback(
    (idx: number) => {
      const clamped = Math.max(0, Math.min(length - 1, idx));
      const el = inputsRef.current[clamped];
      if (!el) return;
      el.focus();
      el.setSelectionRange(0, 1);
    },
    [length],
  );

  return (
    <div
      role="group"
      aria-label={ariaLabel}
      data-testid={testId}
      className={cn("flex justify-center gap-2", className)}
    >
      {cells.map((cell, idx) => (
        <input
          key={idx}
          ref={(el) => {
            inputsRef.current[idx] = el;
          }}
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]*"
          maxLength={1}
          value={cell}
          disabled={disabled}
          aria-label={`${ariaLabel} digit ${idx + 1}`}
          data-testid={testId ? `${testId}-${idx}` : undefined}
          onChange={(e) => {
            setCell(idx, e.target.value);
            const digit = e.target.value.replace(/\D/g, "").slice(-1);
            if (digit && idx < length - 1) focusCell(idx + 1);
          }}
          onKeyDown={(e) => {
            if (e.key === "Backspace") {
              if (!cell && idx > 0) {
                // Empty cell — jump back and clear the previous cell so the
                // user doesn't need two backspaces to delete a digit.
                setCell(idx - 1, "");
                focusCell(idx - 1);
                e.preventDefault();
              } else if (cell) {
                setCell(idx, "");
                e.preventDefault();
              }
            } else if (e.key === "ArrowLeft") {
              e.preventDefault();
              focusCell(idx - 1);
            } else if (e.key === "ArrowRight") {
              e.preventDefault();
              focusCell(idx + 1);
            }
          }}
          onPaste={(e) => {
            // Pasting is NOT blocked here. The Web Interface Guidelines
            // discourage intercepting paste, but a one-time code is the one
            // field where paste is the fastest path (copy from an SMS / email
            // straight into the first cell). The default paste would only
            // fill the focused cell and leave the rest empty, so we take it
            // over to spread the digits across the cells — the same
            // end state the user would get by typing them one by one.
            const pasted = e.clipboardData.getData("text");
            if (!/\d/.test(pasted)) return;
            e.preventDefault();
            setCell(idx, pasted);
            // Move focus to the last filled cell so the user can keep typing.
            const digits = pasted.replace(/\D/g, "");
            const target = Math.min(length - 1, idx + digits.length);
            focusCell(target);
          }}
          onFocus={(e) => e.currentTarget.select()}
          className={cn(
            "h-12 w-11 sm:w-12 text-center text-2xl font-semibold rounded-lg border border-input bg-muted/40 focus-visible:bg-background focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/30 outline-none transition-colors shadow-sm",
            "disabled:cursor-not-allowed disabled:opacity-50",
            cellClassName,
          )}
        />
      ))}
    </div>
  );
}
