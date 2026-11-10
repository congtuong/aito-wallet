import type {  MemberResponse  } from '@/components/members/types/member'

export function findCurrentTenantMember(
  members: MemberResponse[],
  userId: string | null | undefined,
): MemberResponse | null {
  if (!userId) {
    return null
  }

  // A ghost session's `user.id` is the member id (the JWT `sub` is the
  // member), so match both the linked user id and the member id.
  return (
    members.find((member) => member.user_id === userId) ??
    members.find((member) => member.id === userId) ??
    null
  )
}
