// Frontend API client — one namespace per domain.

// --- Helpers ---
export function formatVnd(amount: number | string | undefined): string {
  const n = Number(amount)
  if (!Number.isFinite(n)) return '0 ₫'
  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
  }).format(n)
}
