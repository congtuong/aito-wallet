import type { MemberResponse } from "@/components/members/types/member";

export function getCashOutStatusVariant(status: string) {
  switch (status) {
    case "open":
      return "default";
    case "closed":
      return "secondary";
    case "cancelled":
      return "outline";
    default:
      return "outline";
  }
}

export function getCashOutStatusColor(status: string) {
  switch (status) {
    case "open":
      return "bg-primary/10 text-primary border-primary/20";
    case "closed":
      return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
    case "cancelled":
      return "bg-muted text-muted-foreground border-border";
    default:
      return "";
  }
}

export function getCashOutTransferStatusColor(status: string) {
  switch (status) {
    case "pending":
      return "bg-amber-500/10 text-amber-600 border-amber-500/20";
    case "progressing":
      return "bg-primary/10 text-primary border-primary/20";
    case "partially_paid":
      return "bg-purple-500/10 text-purple-600 border-purple-500/20";
    case "completed":
      return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
    case "rejected":
      return "bg-destructive/10 text-destructive border-destructive/20";
    default:
      return "bg-slate-500/10 text-slate-500 border-slate-500/20";
  }
}

/** Resolves a member id to a display name, falling back to `fallback`. */
export function findCashOutMemberName(
  members: MemberResponse[],
  memberId: string,
  fallback: string,
) {
  const member = members.find((m) => m.id === memberId);
  return member?.name || fallback;
}
