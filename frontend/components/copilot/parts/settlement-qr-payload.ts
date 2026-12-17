export interface SettlementQrItem {
  batch_id: string
  from_member_name?: string | null
  to_member_name?: string | null
  total_amount: number
  transfer_count: number
  transfer_content: string
  bank_name?: string | null
  bank_bin: string
  bank_account_number: string
  bank_account_name: string
  qr_payload: string
}

function asObject(value: unknown): Record<string, unknown> | null {
  return value && typeof value === 'object'
    ? (value as Record<string, unknown>)
    : null
}

function isSettlementItem(value: unknown): value is SettlementQrItem {
  const item = asObject(value)
  return Boolean(item && 'batch_id' in item && 'qr_payload' in item)
}

function unwrapData(value: unknown): unknown {
  const obj = asObject(value)
  if (!obj) return value
  return 'data' in obj ? obj.data : value
}

/**
 * Normalise both settlement tool shapes into a list of QR items:
 *
 * - `settle_all_debts` / `settle_all_debts_from_debtor` → one item in `data`
 * - `bulk_create_net_settlements` → an array in `data.batches`
 *
 * One item = one creditor = one QR card.
 */
export function extractSettlementQrItems(value: unknown): SettlementQrItem[] {
  const data = unwrapData(value)
  const obj = asObject(data)
  if (!obj) return []

  if (Array.isArray(obj.batches)) {
    return obj.batches.filter(isSettlementItem)
  }

  return isSettlementItem(obj) ? [obj] : []
}
