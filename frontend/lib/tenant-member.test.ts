import assert from 'node:assert/strict'
import { describe, test } from 'node:test'

import { findCurrentTenantMember } from './tenant-member.ts'

describe('tenant-member helpers', () => {
  test('findCurrentTenantMember returns linked member for authenticated user', () => {
    const member = findCurrentTenantMember(
      [
        {
          id: 'member-1',
          tenant_id: 'tenant-1',
          user_id: 'user-other',
          name: 'Other User',
          phone: null,
          balance: 0,
          remaining_debt: 0,
          credit: 0,
          role: 'guest',
          joined_at: '2026-04-16T00:00:00Z',
        },
        {
          id: 'member-2',
          tenant_id: 'tenant-1',
          user_id: 'user-1',
          name: 'Current User',
          phone: '0901234567',
          balance: 0,
          remaining_debt: 0,
          credit: 0,
          role: 'member',
          joined_at: '2026-04-16T00:00:00Z',
        },
      ],
      'user-1',
    )

    assert.equal(member?.id, 'member-2')
  })

  test('findCurrentTenantMember returns null when user has no linked tenant member', () => {
    const member = findCurrentTenantMember(
      [
        {
          id: 'member-1',
          tenant_id: 'tenant-1',
          user_id: 'user-other',
          name: 'Other User',
          phone: null,
          balance: 0,
          remaining_debt: 0,
          credit: 0,
          role: 'guest',
          joined_at: '2026-04-16T00:00:00Z',
        },
      ],
      'user-1',
    )

    assert.equal(member, null)
  })
})
