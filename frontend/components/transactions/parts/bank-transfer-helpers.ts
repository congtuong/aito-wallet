import type { MemberResponse } from "@/components/members/types/member";

export function getMemberName(
  members: MemberResponse[],
  memberId: string | null,
): string {
  if (!memberId) return "Unknown";
  return members.find((member) => member.id === memberId)?.name ?? memberId;
}

export function getStatusVariant(status: string) {
  switch (status) {
    case "completed":
      return "secondary";
    case "verified":
      return "secondary";
    case "progressing":
      return "default";
    case "rejected":
      return "destructive";
    default:
      return "outline";
  }
}
