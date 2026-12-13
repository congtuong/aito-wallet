// Frontend API types — canonical mirror of the backend schemas.

// --- Reports ---
export interface CategorySummary {
  category: string
  total_amount: number
  count: number
}

export interface ReportSummary {
  total_payments: number
  total_cash_outs: number
  total_transfers: number
  pending_cash_outs_count: number
  pending_cash_outs_amount: number
  by_category: CategorySummary[]
}

/** One month of money in and out, server-aggregated (not a page of rows). */
export interface MonthlyBreakdown {
  /** ISO date (`YYYY-MM-DD`) marking the month. */
  month: string
  total_payments: number
  total_cash_outs: number
  total_transfers: number
}

/** A single debt row between two members — mirror of the backend
 *  ``courtpay.schemas.report.DebtEntry`` schema. */
export interface DebtEntry {
  from_member_id: string
  from_name: string
  to_member_id: string
  to_name: string
  amount: number
}
