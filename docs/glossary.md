# Glossary

- **Tenant / group** — one badminton group's space; every domain row is scoped
  to it. One user can belong to several.
- **Member / `tenant_members` row** — a membership inside one tenant. Roles:
  `owner`, `admin`, `tenant_admin`, `member`. "Staff" = the last three minus
  plain member (`owner`/`admin`/`tenant_admin`).
- **Ghost** — a membership with `user_id IS NULL`; signs in on the share portal
  with a six-digit PIN. No app bell, no email/Telegram unless an account is
  linked.
- **Host** — the member who created an event. May manage that event; is not
  staff for answering on someone else's behalf.
- **Share token** — `tenants.share_token`, the secret in the group's public
  link (`/t/{tenant}/share?share_token=…`); rotating it invalidates old links
  and the iCal feed.
- **Expense / cash-out** — a shared cost plus its line items and per-member
  splits. `open` until closed; closing turns positive shares into transfers.
- **Split** — how an expense is divided: `equal`, `custom`, `percentage`, or
  `host_pays_all` (event conversion only).
- **Transfer** — money owed between two members; `from_member_id IS NULL` means
  a **top-up** (credit with no sender debt).
- **Settlement batch** — a debtor→creditor request that pays that pair's
  outstanding transfers FIFO; cancelling it withdraws the request, not the debt.
- **Payer** — the member who fronted an expense; shares of the others become
  transfers to them.
- **Balance** — derived figure per member: completed top-ups + amounts owed to
  them − amounts they owe. Positive = the group owes them.
- **Activity log** — audit rows (`action`, `entity_type`, `entity_id`, actor,
  metadata) shown in the Activity feed.
- **Outbox** — `notifications` rows written in the business transaction; the
  ARQ worker drains `delivery_status` per channel.
- **Action token** — signed `/act/<token>` link in an email/Telegram message
  (HMAC over a `notification_action_tokens` row); one use, 30 days.
- **Envelope** — REST: `{ok, data}` / `{ok:false, error}`; MCP:
  `{success, message, data}`.
- **AGUI** — the streaming protocol the agent runtime exposes to the Copilot
  UI.
