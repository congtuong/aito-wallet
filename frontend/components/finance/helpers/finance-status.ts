// Maps raw enum status strings from backend types to localized labels + tone
// classes. Centralized so every tab renders statuses the same way.
//
// Tone classes follow the existing amber/blue/emerald/destructive palette used
// in FinanceTabViews. Every label is a locale key: the caller passes its own
// `t` function and the helper resolves the key, falling back to the English
// text when no translator is given or the key is missing from the dictionary.

export type StatusKind = "cashout" | "payment" | "transfer" | "activity" | "batch";

/** Translator shape the helper accepts: a locale key in, display text out. */
export type StatusTranslator = (key: string) => string;

export interface StatusPresentation {
  /** Translated label shown to the user. */
  label: string;
  /** Tailwind utility classes for the badge background + text + border. */
  tone: string;
}

/** A label is a locale key plus the English text used as its fallback. */
interface StatusLabel {
  /** Locale key resolved through the caller's translator. */
  key: string;
  /** English text used when the key cannot be resolved. */
  en: string;
}

const CASH_OUT_LABELS: Record<string, StatusLabel> = {
  open: { key: "finance.status.cashout.open", en: "Open" },
  pending_approval: {
    key: "finance.status.cashout.pending_approval",
    en: "Awaiting approval",
  },
  closed: { key: "finance.status.cashout.closed", en: "Closed" },
  cancelled: { key: "finance.status.cashout.cancelled", en: "Cancelled" },
};

const PAYMENT_LABELS: Record<string, StatusLabel> = {
  completed: { key: "finance.status.payment.verified", en: "Verified" },
  rejected: { key: "finance.status.payment.rejected", en: "Rejected" },
  pending: { key: "finance.status.payment.pending", en: "Pending" },
};

const TRANSFER_LABELS: Record<string, StatusLabel> = {
  pending: { key: "finance.status.transfer.pending", en: "Pending" },
  progressing: { key: "finance.status.transfer.progressing", en: "In review" },
  partially_paid: {
    key: "finance.status.transfer.partially_paid",
    en: "Partially paid",
  },
  completed: { key: "finance.status.transfer.completed", en: "Completed" },
  rejected: { key: "finance.status.transfer.rejected", en: "Rejected" },
  cancelled: { key: "finance.status.transfer.cancelled", en: "Cancelled" },
};

const BATCH_LABELS: Record<string, StatusLabel> = {
  paid: { key: "finance.status.batch.paid", en: "Paid" },
  pending: { key: "finance.status.batch.pending", en: "Pending" },
  cancelled: { key: "finance.status.batch.cancelled", en: "Cancelled" },
};

const AMBER = "bg-amber-500/10 text-amber-600 border-amber-500/20";
const PRIMARY = "bg-primary/10 text-primary border-primary/20";
const EMERALD = "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
const DESTRUCTIVE = "bg-destructive/10 text-destructive border-destructive/20";
const SLATE = "bg-slate-500/10 text-slate-500 border-slate-500/20";

// Raw back-end values read from CREATE_CASH_OUT-style action enums.
const ACTIVITY_LABELS: Record<string, StatusLabel> = {
  CREATE_CASH_OUT: { key: "finance.status.activity.CREATE_CASH_OUT", en: "Created expense" },
  CLOSE_CASH_OUT: { key: "finance.status.activity.CLOSE_CASH_OUT", en: "Closed expense" },
  CANCEL_CASH_OUT: { key: "finance.status.activity.CANCEL_CASH_OUT", en: "Cancelled expense" },
  CREATE_PAYMENT: { key: "finance.status.activity.CREATE_PAYMENT", en: "Created payment" },
  VERIFY_PAYMENT: { key: "finance.status.activity.VERIFY_PAYMENT", en: "Verified payment" },
  REJECT_PAYMENT: { key: "finance.status.activity.REJECT_PAYMENT", en: "Rejected payment" },
  CREATE_TRANSFER: { key: "finance.status.activity.CREATE_TRANSFER", en: "Created transfer" },
  APPROVE_TRANSFER: { key: "finance.status.activity.APPROVE_TRANSFER", en: "Approved transfer" },
  REJECT_TRANSFER: { key: "finance.status.activity.REJECT_TRANSFER", en: "Rejected transfer" },
  CREATE_SETTLEMENT: { key: "finance.status.activity.CREATE_SETTLEMENT", en: "Opened settlement" },
  CLOSE_SETTLEMENT: { key: "finance.status.activity.CLOSE_SETTLEMENT", en: "Closed settlement" },
  CREATE_MEMBER: { key: "finance.status.activity.CREATE_MEMBER", en: "Added member" },
  UPDATE_MEMBER: { key: "finance.status.activity.UPDATE_MEMBER", en: "Updated member" },
  REMOVE_MEMBER: { key: "finance.status.activity.REMOVE_MEMBER", en: "Removed member" },
};

// Activity log entity types — raw `cash_out`, `payment`, etc. into friendlier
// nouns. Falls back to a Title-Cased version of the snake_case value.
const ACTIVITY_ENTITY_LABELS: Record<string, StatusLabel> = {
  cash_out: { key: "finance.status.entity.cash_out", en: "Expense" },
  payment: { key: "finance.status.entity.payment", en: "Payment" },
  transfer: { key: "finance.status.entity.transfer", en: "Transfer" },
  settlement: { key: "finance.status.entity.settlement", en: "Settlement" },
  member: { key: "finance.status.entity.member", en: "Member" },
  tenant: { key: "finance.status.entity.tenant", en: "Tenant" },
};

export function activityEntityLabel(
  raw: string | null | undefined,
  t?: StatusTranslator,
): string {
  if (!raw) return "—";
  const entry = ACTIVITY_ENTITY_LABELS[raw];
  if (!entry) return raw.replace(/_/g, " ");
  return resolveLabel(entry, t);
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
  "payment:completed": EMERALD,
  "payment:pending": AMBER,
  "payment:rejected": DESTRUCTIVE,
  // transfer
  "transfer:pending": AMBER,
  "transfer:progressing": PRIMARY,
  "transfer:partially_paid": AMBER,
  "transfer:completed": EMERALD,
  "transfer:rejected": DESTRUCTIVE,
  "transfer:cancelled": SLATE,
  // batch
  "batch:paid": EMERALD,
  "batch:pending": AMBER,
  "batch:cancelled": SLATE,
};

const TABLE: Record<StatusKind, Record<string, StatusLabel>> = {
  cashout: CASH_OUT_LABELS,
  payment: PAYMENT_LABELS,
  transfer: TRANSFER_LABELS,
  activity: ACTIVITY_LABELS,
  batch: BATCH_LABELS,
};

// Resolves a label through the caller's translator. The translator returns the
// key itself when a key is unknown, so that case falls back to the English
// text; a missing translator falls back to it too.
function resolveLabel(entry: StatusLabel, t?: StatusTranslator): string {
  if (!t) return entry.en;
  const translated = t(entry.key);
  return translated && translated !== entry.key ? translated : entry.en;
}

export function statusLabel(
  raw: string | null | undefined,
  kind: StatusKind,
  t?: StatusTranslator,
): string {
  if (!raw) return "—";
  const table = TABLE[kind];
  const entry = table[raw];
  if (!entry) return humanize(raw);
  return resolveLabel(entry, t);
}

/**
 * The badge variant a raw status maps to.
 *
 * The mapping lives here, with the tones it mirrors — not inline in a
 * table cell. An unknown status degrades to the neutral variant rather
 * than being rejected.
 */
export function statusVariant(
  raw: string | null | undefined,
  kind: StatusKind,
): "default" | "secondary" | "destructive" | "outline" {
  switch (kind) {
    case "cashout":
      if (raw === "closed") return "secondary";
      if (raw === "cancelled") return "destructive";
      return "default";
    case "payment":
      // A verified top-up stays `completed` on the wire.
      if (raw === "completed") return "secondary";
      if (raw === "rejected") return "destructive";
      return "default";
    case "transfer":
      if (raw === "completed") return "secondary";
      if (raw === "rejected") return "destructive";
      return "default";
    default:
      return "outline";
  }
}

export function statusTone(raw: string | null | undefined, kind: StatusKind): string {
  const key = `${kind}:${raw ?? ""}`;
  return TONES_BY_KIND[key] ?? FALLBACK_TONES[kind];
}

export function statusPresentation(
  raw: string | null | undefined,
  kind: StatusKind,
  t?: StatusTranslator,
): StatusPresentation {
  return { label: statusLabel(raw, kind, t), tone: statusTone(raw, kind) };
}

// Friendly fallback when an unknown enum leaks through.
function humanize(raw: string): string {
  return raw
    .toLowerCase()
    .split("_")
    .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : ""))
    .join(" ");
}
