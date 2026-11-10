import type { MemberResponse } from "@/components/members/types/member";

export function getCashOutStatusVariant(status: string) {
  switch (status) {
    case "open":
    case "pending_approval":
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
    case "pending_approval":
      return "bg-primary/10 text-primary border-primary/20";
    case "closed":
      return "bg-signal-success-muted text-signal-success border-signal-success/20";
    case "cancelled":
      return "bg-muted text-muted-foreground border-border";
    default:
      return "";
  }
}

export function getCashOutTransferStatusColor(status: string) {
  switch (status) {
    case "pending":
      return "bg-signal-warning-muted text-signal-warning border-signal-warning/20";
    case "progressing":
      return "bg-primary/10 text-primary border-primary/20";
    case "partially_paid":
      return "bg-signal-info-muted text-signal-info border-signal-info/20";
    case "completed":
      return "bg-signal-success-muted text-signal-success border-signal-success/20";
    case "rejected":
      return "bg-destructive/10 text-destructive border-destructive/20";
    default:
      return "bg-muted/50 text-muted-foreground border-border";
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
