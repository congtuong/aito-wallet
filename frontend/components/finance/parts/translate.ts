// Shared translator signature for finance sub-components.
// Matches the `t` function returned by `useLocale()`.
export type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;
