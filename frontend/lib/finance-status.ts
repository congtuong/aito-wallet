// Maps raw enum status strings from backend types to localized labels + tone
// classes. Centralized so every tab renders statuses the same way.
//
// Tone classes follow the existing amber/blue/emerald/destructive palette used
// in FinanceTabViews. The localized label key is intentionally missing — the
// caller passes a `t` function so the helper stays pure.

export type StatusKind = "cashout" | "payment" | "transfer" | "activity" | "batch";

export interface StatusPresentation {
  /** Translated label shown to the user. */
  label: string;
  /** Tailwind utility classes for the badge background + text + border. */
  tone: string;
}

const CASH_OUT_LABELS: Record<string, string> = {
  open: "Open",
  closed: "Closed",
  cancelled: "Cancelled",
};

const PAYMENT_LABELS: Record<string, string> = {
  verified: "Verified",
  rejected: "Rejected",
  pending: "Pending",
};

const TRANSFER_LABELS: Record<string, string> = {
  pending: "Pending",
  progressing: "In review",
  completed: "Completed",
  rejected: "Rejected",
  cancelled: "Cancelled",
};

const BATCH_LABELS: Record<string, string> = {
  paid: "Paid",
  pending: "Pending",
  cancelled: "Cancelled",
};

const AMBER = "bg-amber-500/10 text-amber-600 border-amber-500/20";
const PRIMARY = "bg-primary/10 text-primary border-primary/20";
const EMERALD = "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
const DESTRUCTIVE = "bg-destructive/10 text-destructive border-destructive/20";
const SLATE = "bg-slate-500/10 text-slate-500 border-slate-500/20";

// Raw back-end values read from CREATE_CASH_OUT-style action enums.
const ACTIVITY_LABELS: Record<string, string> = {
  CREATE_CASH_OUT: "Created expense",
  CLOSE_CASH_OUT: "Closed expense",
  CANCEL_CASH_OUT: "Cancelled expense",
  CREATE_PAYMENT: "Created payment",
  VERIFY_PAYMENT: "Verified payment",
  REJECT_PAYMENT: "Rejected payment",
  CREATE_TRANSFER: "Created transfer",
  APPROVE_TRANSFER: "Approved transfer",
  REJECT_TRANSFER: "Rejected transfer",
  CREATE_SETTLEMENT: "Opened settlement",
  CLOSE_SETTLEMENT: "Closed settlement",
  CREATE_MEMBER: "Added member",
  UPDATE_MEMBER: "Updated member",
  REMOVE_MEMBER: "Removed member",
};

// Activity log entity types — raw `cash_out`, `payment`, etc. into friendlier
// nouns. Falls back to a Title-Cased version of the snake_case value.
const ACTIVITY_ENTITY_LABELS: Record<string, string> = {
  cash_out: "Expense",
  payment: "Payment",
  transfer: "Transfer",
  settlement: "Settlement",
  member: "Member",
  tenant: "Tenant",
};

export function activityEntityLabel(raw: string | null | undefined): string {
  if (!raw) return "—";
  return ACTIVITY_ENTITY_LABELS[raw] ?? raw.replace(/_/g, " ");
}

const FALLBACK_TONES: Record<StatusKind, string> = {
  cashout: SLATE,
  payment: SLATE,
  transfer: SLATE,
  activity: SLATE,
  batch: SLATE,
};

const TONES_BY_KIND: Record<string, string> = {
  // cashout
  "cashout:open": AMBER,
  "cashout:closed": EMERALD,
  "cashout:cancelled": DESTRUCTIVE,
  // payment
  "payment:verified": EMERALD,
  "payment:pending": AMBER,
  "payment:rejected": DESTRUCTIVE,
  // transfer
  "transfer:pending": AMBER,
  "transfer:progressing": PRIMARY,
  "transfer:completed": EMERALD,
  "transfer:rejected": DESTRUCTIVE,
  "transfer:cancelled": SLATE,
  // batch
  "batch:paid": EMERALD,
  "batch:pending": AMBER,
  "batch:cancelled": SLATE,
};

const TABLE: Record<StatusKind, Record<string, string>> = {
  cashout: CASH_OUT_LABELS,
  payment: PAYMENT_LABELS,
  transfer: TRANSFER_LABELS,
  activity: ACTIVITY_LABELS,
  batch: BATCH_LABELS,
};

export function statusLabel(
  raw: string | null | undefined,
  kind: StatusKind,
): string {
  if (!raw) return "—";
  const table = TABLE[kind];
  return table[raw] ?? humanize(raw);
}

export function statusTone(raw: string | null | undefined, kind: StatusKind): string {
  const key = `${kind}:${raw ?? ""}`;
  return TONES_BY_KIND[key] ?? FALLBACK_TONES[kind];
}

export function statusPresentation(
  raw: string | null | undefined,
  kind: StatusKind,
): StatusPresentation {
  return { label: statusLabel(raw, kind), tone: statusTone(raw, kind) };
}

// Friendly fallback when an unknown enum leaks through.
function humanize(raw: string): string {
  return raw
    .toLowerCase()
    .split("_")
    .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : ""))
    .join(" ");
}
