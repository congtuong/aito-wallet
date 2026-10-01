// TypeScript types matching the backend API schemas.
// These are the canonical frontend types — all components import from here.

// --- Auth ---

export interface RegisterRequest {
  email: string
  password: string
  name: string
  phone?: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface AuthResponse {
  access_token: string
  refresh_token: string
  user_id: string
  name: string
  email: string
}

export interface TokenRefreshRequest {
  refresh_token: string
}

export interface ForgotPasswordRequest {
  email: string
}

export interface ResetPasswordRequest {
  token: string
  new_password: string
}

export interface UserResponse {
  id: string
  email: string
  name: string
  phone?: string | null
  created_at: string
}

export interface UserBankAccountUpdate {
  bank_bin?: string | null
  bank_account_number?: string | null
  bank_account_name?: string | null
}

export interface UserBankAccountResponse {
  bank_bin?: string | null
  bank_account_number?: string | null
  bank_account_name?: string | null
  is_configured: boolean
}

export interface WebhookSecretResponse {
  webhook_secret: string
}

// --- Tenants ---

export interface TenantCreate {
  name: string
  pin?: string
}

export interface TenantJoin {
  invite_code: string
  pin?: string
}

export interface TenantUpdate {
  name?: string
}

export interface TenantResponse {
  id: string
  name: string
  invite_code: string
  has_pin: boolean
  created_at: string
}

/** Shape returned by `GET /api/tenants`. `invite_code` is intentionally
 * omitted — fetch single tenant for it. */
export interface TenantListResponse {
  id: string
  name: string
  has_pin: boolean
  created_at: string
}

// --- Members ---

export interface MemberCreate {
  name: string
  phone?: string
  role?: string
}

export interface MemberUpdate {
  name?: string
  phone?: string
  role?: string
  pin?: string | null
}

export interface LinkedUserSummary {
  id: string
  name: string
  email: string
  avatar_url?: string | null
}

export interface MemberResponse {
  id: string
  tenant_id: string
  user_id?: string | null
  /** Computed by backend: true when no user account is linked yet. */
  is_ghost?: boolean
  name: string
  phone?: string | null
  balance: number
  remaining_debt: number
  credit: number
  role: string
  joined_at: string
  has_pin: boolean
  /** Populated when the member is linked to a user account. */
  linked_user?: LinkedUserSummary | null
  /** ISO timestamp if the member has been soft-archived. */
  archived_at?: string | null
  /** Optional reason captured at archive time. */
  archived_reason?: string | null
}

// --- Merge ---

export interface MergeAbsorbedCount {
  transfers_in: number
  transfers_out: number
  transfers_created: number
  event_votes: number
  events_created: number
  events_host_paid: number
  cash_outs_paid: number
  cash_outs_participated: number
  settlements_in: number
  settlements_out: number
  notifications: number
  activity_log: number
}

export interface MergePreview {
  absorbed_count: MergeAbsorbedCount
  balance_delta: number
  ghost_link_will_absorb: boolean
  warnings: string[]
}

export interface MergeResult {
  survivor_id: string
  absorbed_id: string
  reassigned: MergeAbsorbedCount
  audit_id: string
}

// --- Payments ---

export interface PaymentCreate {
  member_id: string
  amount: number
  source?: string
  description?: string
}

export interface PaymentVerify {
  status: 'verified' | 'rejected'
}

export interface PaymentResponse {
  id: string
  tenant_id: string
  from_member_id: string | null
  to_member_id: string
  amount: number
  source: string
  status: string
  description?: string | null
  verified_by?: string | null
  member_name?: string
  created_at: string
}

export interface BankTransferQRRequest {
  transfer_id: string
  bank_config_id?: string
}

export interface BankTransferQRResponse {
  transfer_id: string
  tenant_id: string
  payer_member_id: string | null
  receiver_member_id: string
  amount: number
  paid_amount?: number
  remaining_amount?: number
  description?: string | null
  transfer_content: string
  status: string
  bank_bin: string
  bank_account_number: string
  bank_account_name: string
  qr_payload: string
  created_at: string
}

// --- Cash Outs ---

export type SplitType = 'equal' | 'custom' | 'percentage'

export interface ParticipantScopedLineItemCreate {
  description: string
  quantity: number
  unit_price: number
  discount_amount?: number
  split_type: SplitType
  participant_ids: string[]
  custom_amounts?: Record<string, number>
  percentages?: Record<string, number>
}

export type CashOutLineItemCreate = ParticipantScopedLineItemCreate

export interface CashOutLineSplitResponse {
  id: string
  cash_out_line_item_id: string
  member_id: string
  share_amount: number
  created_at: string
}

export interface CashOutLineItemResponse {
  id: string
  cash_out_id: string
  description: string
  quantity: number
  unit_price: number
  discount_amount: number
  amount: number
  sort_order: number
  splits: CashOutLineSplitResponse[]
  created_at: string
}

export interface CashOutCreate {
  paid_by: string
  title?: string | null
  category: CashOutCategory
  discount_amount?: number
  line_items: CashOutLineItemCreate[]
  notes?: string | null
}

export interface CashOutUpdate {
  paid_by?: string
  title?: string | null
  category?: CashOutCategory
  discount_amount?: number
  line_items?: CashOutLineItemCreate[]
  notes?: string | null
}

export interface TransferOwnershipRequest {
  new_paid_by: string
}

export interface CashOutResponse {
  id: string
  tenant_id: string
  created_by: string
  paid_by: string
  title: string
  category: string
  total_amount: number
  discount_amount: number
  status: CashOutStatus
  notes?: string | null
  line_items: CashOutLineItemResponse[]
  created_at: string
  closed_at?: string | null
}

export interface CashOutMemberShareResponse {
  cash_out_id: string
  member_id: string
  share_amount: number
}

// --- Cash Out Notes ---

export interface NoteCreate {
  content: string
  attachment_url?: string | null
}

export interface NoteResponse {
  id: string
  cash_out_id: string
  author_member_id: string
  content: string
  attachment_url?: string | null
  created_at: string
}

// --- Transfers ---

export interface TransferCreate {
  from_member_id: string
  to_member_id: string
  amount: number
  description?: string | null
}

export interface TransferResponse {
  id: string
  tenant_id: string
  cash_out_id?: string | null
  from_member_id: string
  to_member_id: string
  amount: number
  paid_amount: number
  remaining_amount: number
  description?: string | null
  created_by: string
  status: string
  settlement_method: string
  completed_at?: string | null
  settled_by_webhook_id?: string | null
  split_id?: string | null
  created_at: string
  from_member_name?: string
  to_member_name?: string
}

// --- Settlements ---

export interface DebtPair {
  from_member_id?: string | null
  to_member_id: string
  to_member_name: string
  total_amount: number
  paid_amount: number
  remaining_amount: number
  transfer_count: number
  transfers?: TransferInPair[]
}

export interface TransferInPair {
  id: string
  amount: number
  paid_amount: number
  remaining_amount: number
  description: string | null
  status: string
  created_at: string
}

export interface SettlementBatchResponse {
  id: string
  tenant_id: string
  from_member_id: string
  to_member_id: string
  total_amount: number
  paid_amount: number
  remaining_amount: number
  transfer_count: number
  status: string
  bank_config_id: string | null
  paid_at: string | null
  created_by: string
  transfer_ids: string[]
  from_member_name: string
  to_member_name: string
}

export interface SettlementQrResponse {
  batch: SettlementBatchResponse
  qr_payload: string | null
  bank_details: {
    bank_bin: string
    bank_account_number: string
    bank_account_name: string
  } | null
}

export interface SettlementCreateRequest {
  to_member_id: string
  bank_config_id?: string | null
  from_member_id?: string | null
}

export interface SettlementConfirmRequest {
  paid_amount: number
}

export type SettlementScope = 'participant' | 'tenant'

export interface NetDebtPair {
  from_member_id: string
  to_member_id: string
  from_member_name: string
  to_member_name: string
  net_amount: number
}

export interface BulkCreateRequest {
  scope: 'self' | 'tenant'
  bank_config_id?: string | null
}

export interface DebtSummaryResponse {
  total_pending_amount: number
  total_remaining_amount: number
  pending_count: number
  progressing_count: number
  partially_paid_count: number
  my_pending_amount: number
  my_remaining_amount: number
  my_credit: number
}

export interface AllPairsResponse {
  /** Pairs where the member is the debtor — they owe each counterparty. */
  owed: DebtPair[]
  /** Pairs where the member is the creditor — counterparties owe them. */
  owed_by: DebtPair[]
}

// --- Recurring ---

export type RecurringCashOutLineItemCreate = ParticipantScopedLineItemCreate

export interface RecurringCashOutLineItemResponse extends ParticipantScopedLineItemCreate {
  amount: number
}

export interface RecurringCashOutCreate {
  paid_by: string
  title: string
  category: CashOutCategory
  discount_amount?: number
  line_items: RecurringCashOutLineItemCreate[]
  cron_pattern: string
}

export interface RecurringCashOutUpdate {
  title?: string
  discount_amount?: number
  line_items?: RecurringCashOutLineItemCreate[]
  cron_pattern?: string
}

export interface RecurringCashOutResponse {
  id: string
  tenant_id: string
  created_by: string
  paid_by: string
  title: string
  category: string
  total_amount: number
  discount_amount: number
  line_items: RecurringCashOutLineItemResponse[]
  cron_pattern: string
  next_run?: string | null
  is_active: boolean
  created_at: string
}

// --- Notifications ---

export interface NotificationAction {
  id: string
  label: string
  url: string
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  variant: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link'
  payload?: Record<string, unknown>
}

export interface NotificationMetadata {
  actions?: NotificationAction[]
  [key: string]: unknown
}

export interface NotificationResponse {
  id: string
  tenant_id: string
  member_id: string
  type: string
  title: string
  message?: string | null
  tenant_name?: string | null
  notif_metadata?: NotificationMetadata | null
  is_read: boolean
  created_at: string
}

// --- Reports ---

export interface CategorySummary {
  category: string
  total_amount: number
  count: number
}

export interface ReportSummary {
  total_payments: number
  total_cash_outs: number
  total_transfers: number
  by_category: CategorySummary[]
}

export interface DebtEntry {
  from_member_id: string
  from_name: string
  to_member_id: string
  to_name: string
  amount: number
}

export interface MonthlyBreakdown {
  month: string
  total_payments: number
  total_cash_outs: number
  total_transfers: number
}

export interface ExportResponse {
  data: string
  format: string
  content_type: string
}

// --- Enums ---

export type CashOutCategory =
  | 'booking'
  | 'ministop'
  | 'coaching'
  | 'equipment'
  | 'other'

export type CashOutStatus = 'open' | 'closed' | 'cancelled'

export type MemberRole = 'owner' | 'admin' | 'member' | 'guest'

// --- Activity Log ---

export interface ActivityLogResponse {
  id: string
  tenant_id: string
  member_id: string
  member_name?: string
  action: string
  entity_type: string
  entity_id: string
  changes?: Record<string, unknown> | null
  created_at: string
}

// --- AI Settings ---

export type AIProvider = 'gemini' | 'openai' | 'anthropic' | 'openrouter'

export interface AISettings {
  provider: AIProvider
  api_key?: string | null
  has_custom_key: boolean
}

export interface AISettingsUpdate {
  provider: AIProvider
  api_key?: string
}

// --- Bank Config ---

export interface BankConfigCreate {
  bank_bin: string
  bank_account_number: string
  bank_account_name: string
  label?: string
  is_default: boolean
}

export interface BankConfigUpdate {
  bank_bin?: string
  bank_account_number?: string
  bank_account_name?: string
  label?: string
  is_default?: boolean
}

export interface BankConfigResponse {
  id: string
  tenant_id: string
  bank_bin: string
  bank_name: string
  bank_short_name: string
  bank_account_number: string
  bank_account_name: string
  label: string | null
  is_default: boolean
  created_at: string
}

export interface BankOption {
  id: number
  name: string
  code: string
  bin: string
  shortName: string
}

// --- Telegram ---

export interface TelegramLinkTokenResponse {
  token: string
  bot_username: string
}

export interface TelegramStatusResponse {
  is_linked: boolean
  telegram_user_id?: string | null
  telegram_chat_id?: string | null
}

// --- Telegram Group Link ---

export interface TenantGroupLinkTokenResponse {
  token: string
  expires_at: string
}
// --- Ghost ---

export interface GhostVerifyRequest {
  member_id: string
  pin: string
}

export interface GhostSetPinRequest {
  member_id: string
  phone: string
  pin: string
}

export interface GhostAuthResponse {
  access_token: string
}

export interface PublicMemberResponse {
  id: string
  name: string
  has_pin: boolean
}

// --- QR Join ---

export interface JoinGhostMatch {
  member_id: string
  name: string
  tenant_id: string
  tenant_name: string
  has_pin: boolean
  /**
   * True when the phone matches a tenant_member that is already paired
   * with a registered user. The wizard routes these to a "log in" CTA
   * instead of the onboarding flow.
   */
  is_linked?: boolean
}

export interface JoinPhoneCheckRequest {
  phone: string
}

export interface JoinPhoneCheckResponse {
  matches: JoinGhostMatch[]
}

export interface JoinVerifyPinRequest {
  member_id: string
  pin: string
}

export interface JoinVerifyPinResponse {
  verified: boolean
}

export interface JoinClaimRequest {
  member_id: string
  email: string
  password: string
  name: string
  pin?: string
}

// --- Agent Sessions ---

export interface AgentSessionCreate {
  name?: string
  channel?: string
}

export interface AgentSessionUpdate {
  name?: string
  messages?: string
}

export interface AgentSessionResponse {
  id: string
  tenant_id: string
  member_id: string
  name?: string | null
  channel: string
  messages?: string | null
  updated_at: string
}

export interface AgentSessionListResponse {
  items: AgentSessionResponse[]
  total: number
}

// --- Events ---

export interface EventCreate {
  title: string
  description?: string | null
  start_time?: string | null
  end_time?: string | null
  location?: string | null
}

export interface EventUpdate {
  title?: string
  description?: string | null
  start_time?: string | null
  end_time?: string | null
  location?: string | null
}

export interface EventVoteResponse {
  id: string
  event_id: string
  voter_member_id: string
  voter_name_snapshot: string
  voter_kind: 'member' | 'ghost'
  vote_kind: 'yes' | 'no'
  voted_at: string
}

export interface EventListResponse {
  id: string
  title: string
  start_time: string | null
  end_time: string | null
  location: string | null
  status: 'open' | 'voting_closed' | 'converted' | 'cancelled'
  vote_count: number
  is_joined: boolean
  created_by_name: string
  created_at: string
}

export interface EventDetailResponse extends EventListResponse {
  description: string | null
  voting_closed_at: string | null
  converted_at: string | null
  cash_out_id: string | null
  host_paid_by_member_id: string | null
  votes: EventVoteResponse[]
}

/** One row of the per-event RSVP roster returned by
 * GET /api/tenants/{tenantId}/events/{eventId}/members. */
export interface EventMemberRosterItem {
  member_id: string
  name: string
  is_ghost: boolean
  vote_kind: 'yes' | 'no' | null
  voted_at: string | null
}

export interface EventMemberRosterResponse {
  event_id: string
  members: EventMemberRosterItem[]
}

export type EventSplitType = 'equal' | 'custom' | 'percentage' | 'host_pays_all'

export interface EventConvertRequest {
  paid_by_member_id: string
  title?: string | null
  category: CashOutCategory
  total_amount: number
  split_type: EventSplitType
  line_item_description?: string
  custom_amounts?: Record<string, number> | null
  percentages?: Record<string, number> | null
  notes?: string | null
}

export interface EventConvertResponse {
  event: EventDetailResponse
  cash_out_id: string
}

export interface EventPublicView {
  id: string
  title: string
  description: string | null
  start_time: string | null
  end_time: string | null
  location: string | null
  status: EventListResponse['status']
  vote_count: number
  my_vote: EventVoteResponse | null
}
