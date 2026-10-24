// Frontend API client — one namespace per domain.

// --- Helpers ---
//
// Money is formatted for the reader's locale: the grouping follows the
// locale ("450,000" in English, "450.000" in Vietnamese), while the
// currency symbol keeps the Vietnamese convention of trailing the
// amount — which is also how the app's own copy writes it.
//
// The locale lives in a module-level variable that `LocaleProvider`
// keeps in sync, so a plain `formatVnd()` call — most of them are not
// inside a React component — still renders the right separators.
//
// VND is a zero-decimal currency: `Intl` must be told so, or it renders
// "500 ₫" with two decimal places it does not have.

type MoneyLocale = "en" | "vi"

const INTL_LOCALE: Record<MoneyLocale, string> = {
  en: "en-US",
  vi: "vi-VN",
}

const VND_SUFFIX = " ₫"

let currentLocale: MoneyLocale = "vi"

/** Point the money formatter at a locale. Called by `LocaleProvider`. */
export function setMoneyLocale(locale: MoneyLocale): void {
  currentLocale = locale
}

export function formatVnd(amount: number | string | undefined): string {
  const n = Number(amount)
  if (!Number.isFinite(n)) return `0${VND_SUFFIX}`
  const grouped = new Intl.NumberFormat(INTL_LOCALE[currentLocale], {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(n)
  return `${grouped}${VND_SUFFIX}`
}
