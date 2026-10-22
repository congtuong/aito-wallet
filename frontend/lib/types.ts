// TypeScript types matching the backend API schemas.
// These are the canonical frontend types — all components import from here.

// --- Auth ---

export interface SendCodeRequest {
  email: string
  name: string
}

export interface VerifyCodeRequest {
  email: string
  code: string
  password: string
  /** Mirror of ``password`` — backend rejects mismatch with 422. */
  confirm_password: string
  name: string
  // Atomic register+join: when present, the backend attaches the new
  // user to the share-tenant in the same transaction. ``tenant_id`` +
  // ``share_token`` together gate the join; ``pin`` is required only
  // when the tenant has an invite PIN set.
  share_token?: string
  tenant_id?: string
  pin?: string
  // Optional E.164 phone. Required for the share-context register path
  // to trigger the ghost-row phone-match merge: the new user inherits
  // the share tenant's matching ghost row, which carries the
  // member-side balance/debt history.
  phone?: string
}

export interface ResendCodeRequest {
  email: string
}

export interface EmailDispatchResponse {
  email_sent: boolean
}

/**
 * @deprecated kept for backward compat with call sites that haven't
 * migrated to the 2-step flow. New code should use sendCode + verifyCode.
 */
export interface RegisterRequest {
  email: string
  password: string
  name: string
  phone?: string
  share_token?: string
  tenant_id?: string
  pin?: string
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
  // Populated only on register+join — lets the frontend route straight
  // to /t/<tenantId>/dashboard without a follow-up /me call.
  tenant_id?: string | null
  member_id?: string | null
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
  /** True once the user has completed email verification. */
  email_verified: boolean
  /**
   * True for a guest (PIN-only) member — the session is described by the
   * tenant member row, so there is no `users` row behind it.
   */
  is_ghost?: boolean
  /** Tenant member id — the `id` of a guest session. */
  member_id?: string
  /** Tenant the member belongs to. */
  tenant_id?: string
  /** Member role inside the tenant (`admin`, `owner`, `member`, …). */
  role?: string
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
  invite_code?: string
  pin?: string
  // Share-portal auto-join. Sent together to let the server attach the
  // brand-new user to the share tenant without an invite_code. Mirrors the
  // backend TenantJoin schema.
  share_token?: string
  tenant_id?: string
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
}

export interface MemberResponse {
  id: string
  tenant_id: string
  /** Null for ghost rows (``user_id IS NULL``). Set once a real user
   *  registers with a matching phone and the row is linked. */
  user_id: string | null
  name: string
  phone?: string | null
  balance: number
  remaining_debt: number
  credit: number
  role: string
  joined_at: string
  /** ISO timestamp if the member has been soft-archived. */
  archived_at?: string | null
  /** Optional reason captured at archive time. */
  archived_reason?: string | null
  /** Marker — non-null when the member has a PIN configured (ghost or
   *  real-user alternate auth). Never contains the plaintext hash. */
  pin_hash?: string | null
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
