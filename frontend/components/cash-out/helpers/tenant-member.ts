import type {  MemberResponse  } from '@/components/members/types/member'

export function findCurrentTenantMember(
  members: MemberResponse[],
  userId: string | null | undefined,
): MemberResponse | null {
  if (!userId) {
    return null
  }

  return members.find((member) => member.user_id === userId) ?? null
}
