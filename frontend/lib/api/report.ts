// Frontend API client — one namespace per domain.
import type { ReportSummary } from '@/components/dashboard/types/report'
import { request } from './http'

// --- Reports ---
export const reportApi = {
  summary(tenantId: string): Promise<ReportSummary> {
    return request(`/api/tenants/${tenantId}/reports/summary`)
  },
}
