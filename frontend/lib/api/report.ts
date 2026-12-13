// Frontend API client — one namespace per domain.
import type { MonthlyBreakdown, ReportSummary } from '@/components/dashboard/types/report'
import { request } from './http'

// --- Reports ---
export const reportApi = {
  summary(tenantId: string): Promise<ReportSummary> {
    return request(`/api/tenants/${tenantId}/reports/summary`)
  },

  /** Money in and out per month, aggregated in the database. */
  monthly(tenantId: string): Promise<MonthlyBreakdown[]> {
    return request(`/api/tenants/${tenantId}/reports/monthly`)
  },
}
