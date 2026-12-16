'use client'

import { useEffect, useState } from 'react'
import { memberApi } from '@/lib/api'
import {
  GET_CACHE_TTL_MS,
  getAccessToken,
  getRequestCacheEpoch,
} from '@/lib/api/http'
import { useAccessToken } from '@/lib/hooks/use-access-token'
import type { MemberResponse } from '@/components/members/types/member'

interface CachedMember {
  member: MemberResponse | null
  expiresAt: number
  epoch: number
}

// Warm start between pages of the same tenant. Mirrors the transport's GET
// cache validity: a write bumps the epoch, the snapshot expires after the
// short window, and entries are scoped to the access token so a different
// caller never paints the previous session's role or balance.
const memberCache = new Map<string, CachedMember>()

function readFreshMember(
  tenantId: string | undefined,
  token: string | null,
): MemberResponse | null | undefined {
  if (!tenantId || typeof window === 'undefined') return undefined
  const key = `${tenantId}\u0000${token ?? ''}`
  const entry = memberCache.get(key)
  if (!entry) return undefined
  if (entry.expiresAt <= Date.now() || entry.epoch !== getRequestCacheEpoch()) {
    memberCache.delete(key)
    return undefined
  }
  return entry.member
}

export interface CurrentTenantMemberState {
  member: MemberResponse | null
  loading: boolean
}

/**
 * The caller's own `TenantMember` row for one tenant, plus whether that
 * identity has settled yet.
 *
 * Permission decisions (admin controls, approve/delete buttons, the PIN
 * card) must not be derived from a *page* of the member list: a tenant with
 * more members than one page silently loses the caller's role. `/members/me`
 * answers from the authenticated identity instead, then the row is fetched
 * for the balance fields the dashboard shows.
 *
 * The result is tagged with the tenant it belongs to, so switching tenants
 * never shows the previous member while the new fetch is in flight.
 */
export function useCurrentTenantMemberState(
  tenantId?: string | null,
): CurrentTenantMemberState {
  const activeTenantId = tenantId ?? null
  const accessToken = useAccessToken()
  const [result, setResult] = useState<{
    tenantId: string | null
    token: string | null
    member: MemberResponse | null
  }>(() => {
    const cached = readFreshMember(activeTenantId ?? undefined, accessToken)
    if (cached !== undefined && activeTenantId) {
      return { tenantId: activeTenantId, token: accessToken, member: cached }
    }
    return { tenantId: null, token: null, member: null }
  })

  useEffect(() => {
    if (!activeTenantId) return
    let cancelled = false
    const startToken = getAccessToken()
    const startEpoch = getRequestCacheEpoch()
    const startKey = `${activeTenantId}\u0000${startToken ?? ''}`
    memberApi
      .me(activeTenantId)
      .then((me) => {
        if (getAccessToken() !== startToken) return null
        return me?.id ? memberApi.getById(activeTenantId, me.id) : null
      })
      .then((full) => {
        if (cancelled || getAccessToken() !== startToken) return
        const member = full ?? null
        if (startEpoch === getRequestCacheEpoch()) {
          memberCache.set(startKey, {
            member,
            expiresAt: Date.now() + GET_CACHE_TTL_MS,
            epoch: startEpoch,
          })
        } else {
          memberCache.delete(startKey)
        }
        setResult({ tenantId: activeTenantId, token: startToken, member })
      })
      .catch(() => {
        if (!cancelled && getAccessToken() === startToken) {
          setResult({ tenantId: activeTenantId, token: startToken, member: null })
        }
      })
    return () => {
      cancelled = true
    }
  }, [activeTenantId, accessToken])

  const settled =
    result.tenantId === activeTenantId && result.token === accessToken
  return {
    member: settled ? result.member : null,
    loading: Boolean(activeTenantId) && !settled,
  }
}

export function useCurrentTenantMember(
  tenantId?: string | null,
): MemberResponse | null {
  return useCurrentTenantMemberState(tenantId).member
}
