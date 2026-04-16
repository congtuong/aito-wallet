import type { MemberResponse } from './types'

export function findCurrentTenantMember(
  members: MemberResponse[],
  userId: string | null | undefined,
): MemberResponse | null {
  if (!userId) {
    return null
  }

  return members.find((member) => member.user_id === userId) ?? null
}
