/**
 * Helpers for <Input type="number">-style controls that must reject
 * non-numeric text. HTML5 type="number" lets some keyboards (and paste) send
 * letters; these helpers strip them out and expose a clean integer string
 * suitable for both controlled `value` props and `parseInt`/`Number`.
 */

/** Strip everything except ASCII digits. Preserves the empty string. */
export function digitsOnly(raw: string): string {
  return raw.replace(/[^0-9]/g, "");
}

/**
 * React onChange handler for integer-only inputs.
 *
 * Use when the underlying <Input type="number"> must never display letters.
 * Stores the sanitized string in state; submit code can `parseInt` or `Number`
 * it directly.
 *
 *   onChange={numericInputChange(setAmount)}
 */
export function numericInputChange(
  setter: (next: string) => void,
): (event: React.ChangeEvent<HTMLInputElement>) => void {
  return (event) => setter(digitsOnly(event.target.value));
}

/**
 * React onChange handler for integer inputs whose state is already a number.
 * Writes `Number.isFinite(parsed) ? parsed : fallback` so the field shows the
 * numeric value cleanly (no leading zero quirks from controlled strings).
 */
export function numericInputChangeToNumber(
  setter: (next: number) => void,
  fallback = 0,
): (event: React.ChangeEvent<HTMLInputElement>) => void {
  return (event) => {
    const parsed = parseInt(digitsOnly(event.target.value), 10);
    setter(Number.isFinite(parsed) ? parsed : fallback);
  };
}
