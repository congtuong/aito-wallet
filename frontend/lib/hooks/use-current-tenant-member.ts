'use client'

import { useEffect, useState } from 'react'
import { memberApi } from '@/lib/api'
import type { MemberResponse } from '@/components/members/types/member'

/**
 * The caller's own `TenantMember` row for one tenant.
 *
 * Permission decisions (admin controls, approve/delete buttons, the PIN
 * card) must not be derived from a *page* of the member list: a tenant with
 * more members than one page silently loses the caller's role. `/members/me`
 * answers from the authenticated identity instead, then the row is fetched
 * for the balance fields the dashboard shows.
 */
export function useCurrentTenantMember(
  tenantId?: string | null,
): MemberResponse | null {
  const [member, setMember] = useState<MemberResponse | null>(null)

  useEffect(() => {
    if (!tenantId) return
    let cancelled = false
    memberApi
      .me(tenantId)
      .then((me) => (me?.id ? memberApi.getById(tenantId, me.id) : null))
      .then((full) => {
        if (!cancelled) setMember(full ?? null)
      })
      .catch(() => {
        if (!cancelled) setMember(null)
      })
    return () => {
      cancelled = true
    }
  }, [tenantId])

  return member
}
