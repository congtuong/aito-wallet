// Frontend API client — one namespace per domain.

// --- Helpers ---
//
// Money is formatted for the reader's locale, not a hardcoded one. The
// locale lives in a module-level variable that `LocaleProvider` keeps in
// sync, so a plain `formatVnd()` call — most of them are not inside a
// React component — still renders the right separators and symbol.
//
// VND is a zero-decimal currency: `Intl` must be told so, or it renders
// "500.000 ₫" with three decimal places it does not have.

type MoneyLocale = "en" | "vi"

const INTL_LOCALE: Record<MoneyLocale, string> = {
  en: "en-US",
  vi: "vi-VN",
}

let currentLocale: MoneyLocale = "vi"

/** Point the money formatter at a locale. Called by `LocaleProvider`. */
export function setMoneyLocale(locale: MoneyLocale): void {
  currentLocale = locale
}

export function formatVnd(amount: number | string | undefined): string {
  const n = Number(amount)
  if (!Number.isFinite(n)) return "0 ₫"
  return new Intl.NumberFormat(INTL_LOCALE[currentLocale], {
    style: "currency",
    currency: "VND",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(n)
}
