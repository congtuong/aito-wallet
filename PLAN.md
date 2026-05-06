# Badminton Fee Management - Definitive Plan

## Overview

SaaS-scale group expense management for badminton groups (and beyond). Multi-tenant, supports ghost members, multiple payment sources, flexible splitting, and full audit trail.

## Tech Stack

| Layer | Choice |
|-------|--------|
| Backend | FastAPI (Python 3.13) |
| Database | PostgreSQL (async via asyncpg + SQLAlchemy) |
| Migrations | Alembic |
| Auth | JWT (PyJWT + passlib/bcrypt) |
| Frontend | Next.js + TailwindCSS + GSAP |
| Payments | Multi-provider webhooks (SePay, extensible) + manual recording |
| Runtime | uv (Python package manager) |
| Infra | Docker Compose (PostgreSQL + backend + frontend) |

---

## Database Schema

### users (app accounts)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| email | VARCHAR UNIQUE | Login identifier |
| password_hash | VARCHAR | bcrypt |
| name | VARCHAR | Display name |
| phone | VARCHAR | Optional, used for auto-linking to tenant_members |
| created_at | TIMESTAMP | |

### tenants (groups)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| name | VARCHAR | Group name |
| invite_code | VARCHAR UNIQUE | Shareable join code |
| webhook_secret | VARCHAR | Webhook verification secret |
| created_at | TIMESTAMP | |

### tenant_members (people in a group, may or may not have app account)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| user_id | UUID FK users NULLABLE | NULL = ghost member (no app account) |
| name | VARCHAR | Display name |
| phone | VARCHAR | Used for payment provider auto-matching |
| balance | INTEGER DEFAULT 0 | VND, stored + recalculated |
| role | ENUM | owner, admin, member, guest |
| joined_at | TIMESTAMP | |

### payments (money in)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| member_id | UUID FK tenant_members | Who paid |
| amount | INTEGER | VND |
| source | ENUM | sepay, vnpay, momo, cash, bank_transfer, manual |
| status | ENUM | pending, verified, rejected |
| verified_by | UUID FK tenant_members NULLABLE | NULL for auto-verified webhooks |
| description | TEXT | |
| transaction_id | VARCHAR | External ref from provider |
| provider | VARCHAR NULLABLE | Payment provider name (null for manual/cash) |
| raw_payload | JSONB | Full webhook body |
| created_at | TIMESTAMP | |

### cash_outs (expenses / money out)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| created_by | UUID FK tenant_members | Who created the record |
| paid_by | UUID FK tenant_members | Who actually paid (fronted the money) |
| title | VARCHAR | e.g. "Court booking Tuesday" |
| category | ENUM | booking, ministop, coaching, equipment, other |
| total_amount | INTEGER | VND |
| split_type | ENUM | equal, custom, percentage |
| status | ENUM | open, closed, cancelled |
| notes | TEXT | |
| created_at | TIMESTAMP | |
| closed_at | TIMESTAMP NULLABLE | |

### cash_out_participants
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| cash_out_id | UUID FK cash_outs | |
| member_id | UUID FK tenant_members | |
| share_amount | INTEGER | Per-person share (VND) |

### transfers (peer-to-peer between members)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| from_member_id | UUID FK tenant_members | Payer |
| to_member_id | UUID FK tenant_members | Receiver |
| amount | INTEGER | VND |
| description | TEXT | |
| created_by | UUID FK tenant_members | Who recorded it |
| created_at | TIMESTAMP | |

### recurring_cash_outs (auto-repeating expenses)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| title | VARCHAR | |
| category | ENUM | Same as cash_outs |
| total_amount | INTEGER | |
| split_type | ENUM | equal, custom, percentage |
| participant_ids | JSONB | List of member IDs |
| custom_splits | JSONB NULLABLE | {member_id: amount} if custom |
| cron_pattern | VARCHAR | e.g. "weekly:tue", "monthly:1" |
| next_run | TIMESTAMP | |
| is_active | BOOLEAN DEFAULT true | |
| created_by | UUID FK tenant_members | |
| created_at | TIMESTAMP | |

### cash_out_notes (comments + attachments)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| cash_out_id | UUID FK cash_outs | |
| author_member_id | UUID FK tenant_members | |
| content | TEXT | |
| attachment_url | VARCHAR NULLABLE | |
| created_at | TIMESTAMP | |

### activity_logs (audit trail)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| member_id | UUID FK tenant_members | Who did it |
| action | VARCHAR | created, updated, deleted, verified, joined, left |
| entity_type | VARCHAR | cash_out, payment, member, transfer, etc. |
| entity_id | UUID | |
| changes | JSONB NULLABLE | {field: {old, new}} |
| created_at | TIMESTAMP | |

### notifications
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK tenants | |
| member_id | UUID FK tenant_members | Recipient |
| type | VARCHAR | new_cash_out, payment_received, balance_negative, etc. |
| title | VARCHAR | |
| message | TEXT | |
| is_read | BOOLEAN DEFAULT false | |
| created_at | TIMESTAMP | |

---

## API Endpoints

### Auth
```
POST   /api/auth/register          # email + password + name + phone(optional)
POST   /api/auth/login             # email + password -> JWT
GET    /api/auth/me                # current user + their tenants
```

### Tenants
```
POST   /api/tenants                # Create group
GET    /api/tenants                # My groups
POST   /api/tenants/join           # Join via invite code
DELETE /api/tenants/{id}/leave     # Leave group
GET    /api/tenants/{id}           # Group info + invite code
PATCH  /api/tenants/{id}           # Update group name
DELETE /api/tenants/{id}           # Delete group (owner only)
```

### Members
```
GET    /api/tenants/{id}/members           # List + balances
POST   /api/tenants/{id}/members           # Add member (ghost or invite)
PATCH  /api/tenants/{id}/members/{mid}     # Edit member
DELETE /api/tenants/{id}/members/{mid}     # Remove member
```

### Webhook
```
POST   /api/webhooks/{provider}/{tenant_id}  # Provider webhook -> match phone -> record payment
```

### Payments
```
POST   /api/tenants/{id}/payments              # Record manual payment
GET    /api/tenants/{id}/payments              # List all payments (filter by member/source/status)
GET    /api/tenants/{id}/members/{mid}/payments # Per-member payment history
PATCH  /api/tenants/{id}/payments/{pid}        # Verify/reject manual payment
```

### Cash Outs
```
POST   /api/tenants/{id}/cash-outs              # Create (equal/custom split, participants)
GET    /api/tenants/{id}/cash-outs              # List (filter category/date/status)
GET    /api/tenants/{id}/cash-outs/{cid}        # Detail + participant breakdown
PATCH  /api/tenants/{id}/cash-outs/{cid}        # Edit (add/remove participants, adjust amounts)
DELETE /api/tenants/{id}/cash-outs/{cid}        # Delete (reverse balance deductions)
POST   /api/tenants/{id}/cash-outs/{cid}/close  # Close -> lock + deduct balances
POST   /api/tenants/{id}/cash-outs/{cid}/cancel # Cancel -> reverse deductions
```

### Cash Out Notes
```
POST   /api/tenants/{id}/cash-outs/{cid}/notes  # Add note/attachment
GET    /api/tenants/{id}/cash-outs/{cid}/notes   # List notes
DELETE /api/tenants/{id}/cash-outs/{cid}/notes/{nid} # Delete note
```

### Transfers
```
POST   /api/tenants/{id}/transfers              # Record transfer between members
GET    /api/tenants/{id}/transfers              # List transfers
DELETE /api/tenants/{id}/transfers/{tid}        # Delete transfer
```

### Recurring
```
POST   /api/tenants/{id}/recurring              # Create recurring cash out
GET    /api/tenants/{id}/recurring              # List recurring
PATCH  /api/tenants/{id}/recurring/{rid}        # Edit
DELETE /api/tenants/{id}/recurring/{rid}        # Delete
POST   /api/tenants/{id}/recurring/{rid}/toggle # Pause/resume
```

### Reports
```
GET    /api/tenants/{id}/reports/summary        # Overview: totals by category, debts
GET    /api/tenants/{id}/reports/monthly        # Monthly breakdown
GET    /api/tenants/{id}/reports/debts          # Who owes whom + simplified debts
GET    /api/tenants/{id}/reports/export?format=csv  # Export data
```

### Notifications
```
GET    /api/tenants/{id}/notifications          # My notifications
PATCH  /api/tenants/{id}/notifications/{nid}    # Mark read
POST   /api/tenants/{id}/notifications/read-all # Mark all read
```

### Activity Log
```
GET    /api/tenants/{id}/activity               # Paginated audit trail
```

---

## Architecture Principles (SOLID)

### Single Responsibility
- Each service handles one domain: `PaymentService`, `CashOutService`, `TransferService`, `BalanceService`
- Routers are thin — only HTTP parsing/response, delegate to services
- Models define schema only, no business logic

### Open/Closed (extensibility via abstractions)
- **Payment parsing**: `PaymentParser` protocol — each provider (SePay, VNPay, MoMo) implements `parse(payload) -> ParsedPayment`. Add new providers without touching existing code.
- **Split strategies**: `SplitStrategy` protocol — `EqualSplit`, `CustomSplit`, `PercentageSplit`. Add new split types without modifying existing ones.
- **Notification channels**: `NotificationChannel` protocol — `InAppChannel`, `EmailChannel`, `TelegramChannel`. Add new channels later.

### Liskov Substitution
- All parsers, strategies, and channels are interchangeable via their protocols
- Services depend on protocols, not concrete implementations

### Interface Segregation
- Small, focused protocols: `PaymentParser` only parses, `PaymentVerifier` only verifies
- No god-interfaces

### Dependency Inversion
- Services receive dependencies via constructor injection (FastAPI `Depends`)
- `PaymentService` depends on `PaymentParser` protocol, not `SePayParser` directly
- Easy to swap implementations for testing (mock parser, mock notifier)

### Layer Dependency Flow (DDD)
```
Router -> services/{domain}/service.py -> shared/repository.py
                                   \-> protocols.py (domain-specific abstractions)
                                       \-> concrete implementations in same domain folder
```
- Each domain is self-contained: service, protocols, and implementations together
- Routers never touch the database directly
- Services never return HTTP responses
- Adding a new domain = add a new folder, no existing code changes

---

## Backend Structure

```
backend/
├── Dockerfile
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI app + startup
│   ├── config.py                   # pydantic-settings
│   ├── database.py                 # Async SQLAlchemy engine + session
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── jwt.py                  # Create/verify tokens
│   │   └── password.py             # Hash/verify passwords
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── tenant.py
│   │   ├── tenant_member.py
│   │   ├── payment.py
│   │   ├── cash_out.py             # CashOut + CashOutParticipant
│   │   ├── transfer.py
│   │   ├── recurring_cash_out.py
│   │   ├── cash_out_note.py
│   │   ├── activity_log.py
│   │   └── notification.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── tenant.py
│   │   ├── member.py
│   │   ├── payment.py
│   │   ├── cash_out.py
│   │   ├── transfer.py
│   │   ├── recurring.py
│   │   ├── report.py
│   │   └── notification.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── tenants.py
│   │   ├── members.py
│   │   ├── webhooks.py
│   │   ├── payments.py
│   │   ├── cash_outs.py
│   │   ├── transfers.py
│   │   ├── recurring.py
│   │   ├── reports.py
│   │   ├── notifications.py
│   │   └── activity.py
│   ├── services/                     # DDD — organized by domain
│   │   ├── __init__.py
│   │   ├── auth/
│   │   │   ├── __init__.py
│   │   │   ├── service.py            # Register, login, auto-link ghost members
│   │   │   └── protocols.py          # AuthService protocols
│   │   ├── tenants/
│   │   │   ├── __init__.py
│   │   │   ├── service.py            # Create, join, invite code management
│   │   │   └── protocols.py
│   │   ├── members/
│   │   │   ├── __init__.py
│   │   │   ├── service.py            # Add ghost, list, edit, link to user
│   │   │   └── balance.py            # Recalculate member balance
│   │   ├── payments/
│   │   │   ├── __init__.py
│   │   │   ├── service.py            # Payment orchestration (depends on PaymentParser)
│   │   │   ├── protocols.py          # PaymentParser protocol
│   │   │   ├── sepay.py              # SePay parser implementation
│   │   │   ├── vnpay.py              # VNPay parser (future)
│   │   │   └── momo.py               # MoMo parser (future)
│   │   ├── cash_outs/
│   │   │   ├── __init__.py
│   │   │   ├── service.py            # Create, close, cancel (depends on SplitStrategy)
│   │   │   ├── protocols.py          # SplitStrategy protocol
│   │   │   ├── equal_split.py        # EqualSplit implementation
│   │   │   ├── custom_split.py       # CustomSplit implementation
│   │   │   └── percentage_split.py   # PercentageSplit implementation
│   │   ├── transfers/
│   │   │   ├── __init__.py
│   │   │   └── service.py            # Peer-to-peer transfer
│   │   ├── recurring/
│   │   │   ├── __init__.py
│   │   │   └── service.py            # Cron runner, auto-create cash outs
│   │   ├── reporting/
│   │   │   ├── __init__.py
│   │   │   ├── service.py            # Summary, monthly, debts
│   │   │   ├── debt.py               # Debt simplification algorithm
│   │   │   └── export.py             # CSV/PDF export
│   │   └── notifications/
│   │       ├── __init__.py
│   │       ├── service.py            # Notification orchestration (depends on Channel)
│   │       ├── protocols.py          # NotificationChannel protocol
│   │       ├── in_app.py             # In-app notification implementation
│   │       ├── email.py              # Email channel (future)
│   │       └── telegram.py           # Telegram channel (future)
│   ├── shared/
│   │   ├── __init__.py
│   │   ├── repository.py            # Base repository protocol + SQLAlchemy impl
│   │   ├── dependencies.py          # get_current_user, get_tenant_member
│   │   └── tenant_middleware.py     # Tenant isolation + permission check
├── alembic/
│   ├── env.py
│   └── versions/
├── tests/
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_members.py
│   ├── test_payments.py
│   ├── test_cash_outs.py
│   ├── test_transfers.py
│   ├── test_recurring.py
│   ├── test_reports.py
│   └── test_balance.py
├── pyproject.toml
└── .env.example

docker-compose.yml                  # Root: Default (Dev) services
docker-compose.dev.yml              # Dev specific (ports, hot-reload)
docker-compose.prod.yml             # Prod specific (no ports, nginx only)
frontend/
├── Dockerfile
```

---

## Frontend Structure (Next.js)

```
frontend/
├── Dockerfile
├── app/
│   ├── layout.tsx
│   ├── page.tsx                        # Landing
│   ├── (auth)/
│   │   ├── login/page.tsx
│   │   └── register/page.tsx
│   ├── (app)/
│   │   ├── layout.tsx                  # Authenticated layout + tenant selector
│   │   ├── t/
│   │   │   └── [tenantId]/
│   │   │       ├── page.tsx            # Dashboard
│   │   │       ├── members/
│   │   │       │   ├── page.tsx        # Member list + balances
│   │   │       │   └── new/page.tsx    # Add member
│   │   │       ├── cash-outs/
│   │   │       │   ├── page.tsx        # Cash out list
│   │   │       │   ├── new/page.tsx    # Create cash out
│   │   │       │   └── [id]/page.tsx   # Detail + notes
│   │   │       ├── transfers/
│   │   │       │   └── page.tsx        # Transfers + new
│   │   │       ├── recurring/
│   │   │       │   └── page.tsx        # Recurring management
│   │   │       ├── history/
│   │   │       │   └── page.tsx        # Full activity history
│   │   │       ├── reports/
│   │   │       │   └── page.tsx        # Reports + export
│   │   │       └── settings/
│   │   │           └── page.tsx        # Group settings, invite code
│   │   ├── join/page.tsx              # Join group
│   │   └── profile/page.tsx           # User profile
├── components/
│   ├── ui/                            # shadcn/ui components
│   ├── BalanceBadge.tsx
│   ├── MemberSelector.tsx
│   ├── SplitForm.tsx                  # Equal/custom/percentage split
│   ├── PaymentTable.tsx
│   └── DebtGraph.tsx                  # Visual debt relationships
├── lib/
│   ├── api.ts                         # API client with auth
│   └── utils.ts
├── package.json
└── tailwind.config.ts
```

---

## Balance Logic

```
member.balance =
    SUM(payments WHERE member_id=x AND status=verified).amount
  + SUM(cash_outs WHERE paid_by=x AND status=closed).total_amount    -- payer gets credited
  - SUM(cash_out_participants WHERE member_id=x AND cash_out.status=closed).share_amount  -- everyone's share
  + SUM(transfers WHERE to_member_id=x).amount
  - SUM(transfers WHERE from_member_id=x).amount
```

### How it works (Approach A — single operation)

When a cash out is **closed**:
- **Payer**: balance += total_amount (they fronted the money) - their_share (they still owe their part)
- **Other participants**: balance -= their_share
- Net effect: zero across the group (money just redistributed)
- Example: 500k court, 5 people, John paid → John: +400k, others: -100k each

When a cash out is **cancelled**:
- Reverse all balance changes from when it was closed

### Payments (topping up)
- Provider webhooks (SePay, VNPay, MoMo, etc.): auto-verified, balance += amount
- Manual: pending until admin verifies, then balance += amount

- Stored on `tenant_members.balance` for read performance
- Recalculated on every mutation
- Can go negative = member owes money

---

## Dependencies

### Backend (pyproject.toml)
```toml
[project]
requires-python = ">=3.13"
dependencies = [
    "fastapi",
    "uvicorn[standard]",
    "sqlalchemy[asyncio]",
    "asyncpg",
    "alembic",
    "pydantic-settings",
    "python-dotenv",
    "PyJWT",
    "passlib[bcrypt]",
    "python-multipart",
]

[dependency-groups]
dev = [
    "pytest",
    "pytest-asyncio",
    "httpx",
    "pytest-cov",
    "aiosqlite",
]
```

### Docker Compose
```yaml
# docker-compose.yml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: badminton
      POSTGRES_USER: app
      POSTGRES_PASSWORD: password
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    env_file: .env
    depends_on:
      - db

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    depends_on:
      - backend

volumes:
  pgdata:
```

### Commands (uv)
```bash
uv init                           # Initialize project
uv add fastapi uvicorn ...        # Add dependencies
uv add --group dev pytest ...     # Add dev dependencies
uv run uvicorn app.main:app       # Run server
uv run pytest                     # Run tests
uv run alembic upgrade head       # Run migrations
```

### Frontend (package.json)
```
next, react, tailwindcss, gsap, shadcn/ui, lucide-react
```

---

## Implementation Phases (TDD — RED/GREEN/REFACTOR)

Each step follows: **Write test → Confirm it fails (RED) → Implement minimum code (GREEN) → Refactor (REFACTOR)**

---

### Step 1: Project Scaffold
**What**: FastAPI app, SQLAlchemy async engine, Alembic config, Docker Compose, uv
**No TDD needed** — infrastructure setup
- `docker-compose.yml` — Default development services
- `docker-compose.prod.yml` — Production services behind Nginx
- `backend/Dockerfile` — Python 3.13 image, uv installed
- `frontend/Dockerfile` — Node 22 image
- Create `backend/` directory with `pyproject.toml`, dependencies via `uv`
- `app/main.py` — FastAPI app with health check
- `app/config.py` — Settings from env vars
- `app/database.py` — async engine + session factory
- `alembic/` initialized
- `.env.example` with DATABASE_URL, JWT_SECRET
- **Verify**: `docker compose up` starts all services, `GET /health` returns 200

---

### Step 2: Base Repository Protocol + SQLAlchemy Implementation
**SOLID**: Dependency Inversion — services depend on protocol, not SQLAlchemy

**RED** — Write tests:
```python
# tests/test_repository.py
async def test_create_entity():
    """Can create and retrieve an entity via repository"""
async def test_get_by_id_not_found():
    """Returns None for non-existent ID"""
async def test_list_with_filter():
    """Can filter entities by field"""
async def test_update_entity():
    """Can update specific fields"""
async def test_delete_entity():
    """Can soft/hard delete an entity"""
```

**GREEN** — Implement:
- `shared/repository.py` — `RepositoryProtocol` (typing.Protocol) with generic CRUD methods
- `shared/repository.py` — `SQLAlchemyRepository` implementing the protocol
- Register as FastAPI dependency

**REFACTOR** — Extract common patterns, ensure protocol is clean

---

### Step 3: Models + Initial Migration
**No TDD needed** — schema definition
- `models/user.py` — User model
- `models/tenant.py` — Tenant model
- `models/tenant_member.py` — TenantMember model
- `models/payment.py` — Payment model
- `models/cash_out.py` — CashOut + CashOutParticipant models
- `models/transfer.py` — Transfer model
- `models/activity_log.py` — ActivityLog model
- `models/notification.py` — Notification model
- Alembic initial migration: `alembic revision --autogenerate`
- **Verify**: `alembic upgrade head` succeeds, all tables exist

---

### Step 4: Auth Service (DDD: `services/auth/`)

**4a. Password hashing**

**RED**:
```python
# tests/test_auth.py
def test_hash_password_returns_different_hash():
def test_verify_password_correct():
def test_verify_password_wrong():
```

**GREEN**: `auth/password.py` — hash + verify using passlib/bcrypt

**4b. JWT tokens**

**RED**:
```python
def test_create_token_contains_user_id():
def test_verify_valid_token():
def test_verify_expired_token_raises():
def test_verify_invalid_token_raises():
```

**GREEN**: `auth/jwt.py` — create + verify tokens

**4c. Auth service**

**RED**:
```python
async def test_register_new_user():
async def test_register_duplicate_email_raises():
async def test_login_correct_password():
async def test_login_wrong_password_raises():
async def test_login_nonexistent_user_raises():
async def test_get_current_user_valid_token():
async def test_get_current_user_invalid_token_raises():
```

**GREEN**:
- `services/auth/protocols.py` — `AuthServiceProtocol`
- `services/auth/service.py` — implementation using repository protocol
- `shared/dependencies.py` — `get_current_user` dependency
- `routers/auth.py` — register, login, me endpoints
- `schemas/auth.py` — request/response schemas

**REFACTOR**: Ensure service doesn't import SQLAlchemy, only protocol

---

### Step 5: Tenant Service (DDD: `services/tenants/`)

**RED**:
```python
# tests/test_tenants.py
async def test_create_tenant_with_owner():
    """Creator becomes owner member"""
async def test_create_tenant_generates_invite_code():
async def test_join_tenant_with_valid_code():
async def test_join_tenant_with_invalid_code_raises():
async def test_join_tenant_already_member_raises():
async def test_list_my_tenants():
async def test_leave_tenant():
async def test_leave_tenant_owner_raises():
async def test_delete_tenant_owner_only():
```

**GREEN**:
- `services/tenants/protocols.py` — `TenantServiceProtocol`
- `services/tenants/service.py` — implementation
- `routers/tenants.py` — CRUD endpoints
- `schemas/tenant.py`

**REFACTOR**: Extract invite code generation, ensure tenant isolation

---

### Step 6: Member Service (DDD: `services/members/`)

**RED**:
```python
# tests/test_members.py
async def test_add_ghost_member():
    """Add member without user_id (ghost)"""
async def test_add_member_duplicate_phone_raises():
async def test_list_members_with_balances():
async def test_edit_member_name():
async def test_remove_member():
async def test_remove_member_with_balance_raises():
    """Can't remove member who owes/is owed money"""
async def test_auto_link_ghost_on_register():
    """Registering with matching phone links ghost member to user"""
```

**GREEN**:
- `services/members/protocols.py`
- `services/members/service.py`
- `services/members/balance.py` — standalone balance recalculation
- `routers/members.py`
- `schemas/member.py`

**REFACTOR**: Balance recalculation is pure function, easily testable

---

### Step 7: Payment Service — Protocols + SePay (DDD: `services/payments/`)

**7a. PaymentParser protocol**

**RED**:
```python
# tests/test_payment_parsers.py
async def test_sepay_parser_extracts_amount():
async def test_sepay_parser_extracts_phone():
async def test_sepay_parser_extracts_transaction_id():
async def test_sepay_parser_invalid_payload_raises():
async def test_sepay_parser_missing_fields_raises():
```

**GREEN**:
- `services/payments/protocols.py` — `PaymentParser` protocol:
  ```python
  class PaymentParser(Protocol):
      def parse(self, payload: dict) -> ParsedPayment: ...
      def validate(self, payload: dict, secret: str) -> bool: ...
  ```
- `services/payments/sepay.py` — SePay implementation
- `schemas/payment.py` — `ParsedPayment` dataclass

**7b. Payment service**

**RED**:
```python
# tests/test_payments.py
async def test_process_webhook_payment():
    """Webhook creates payment + updates balance"""
async def test_process_webhook_auto_registers_ghost():
    """Unknown phone auto-creates ghost member"""
async def test_process_webhook_duplicate_transaction_ignored():
async def test_record_manual_payment():
async def test_verify_manual_payment():
async def test_reject_manual_payment():
async def test_list_payments_filtered_by_source():
async def test_list_payments_filtered_by_member():
```

**GREEN**:
- `services/payments/service.py` — depends on `PaymentParser` protocol (injected)
- `routers/webhooks.py` — `POST /api/webhooks/{provider}/{tenant_id}`
- `routers/payments.py` — manual payment CRUD + verification
- Wire SePay parser via FastAPI `Depends` for provider="sepay"

**REFACTOR**: Ensure adding VNPay/MoMo = new file only, zero changes to service.py

---

### Step 8: Cash Out Service — Protocols + Split Strategies (DDD: `services/cash_outs/`)

**8a. SplitStrategy protocol**

**RED**:
```python
# tests/test_split_strategies.py
def test_equal_split_5_people_500k():
    assert splits == [100000, 100000, 100000, 100000, 100000]
def test_equal_split_remainder_goes_to_first():
    """500k / 3 = [166667, 166667, 166666]"""
def test_custom_split_validates_total():
    """Custom splits must sum to total_amount"""
def test_custom_split_invalid_total_raises():
def test_percentage_split():
def test_percentage_split_not_100_raises():
```

**GREEN**:
- `services/cash_outs/protocols.py` — `SplitStrategy` protocol:
  ```python
  class SplitStrategy(Protocol):
      def calculate(self, total: int, participant_ids: list[str], config: dict | None) -> dict[str, int]: ...
  ```
- `services/cash_outs/equal_split.py`
- `services/cash_outs/custom_split.py`
- `services/cash_outs/percentage_split.py`

**8b. Cash out service**

**RED**:
```python
# tests/test_cash_outs.py
async def test_create_cash_out_equal_split():
async def test_create_cash_out_custom_split():
async def test_close_cash_out_updates_balances():
    """Payer gets +total-share, others get -share"""
async def test_close_cash_out_balance_example():
    """500k, 5 people, John paid → John: +400k, others: -100k"""
async def test_cancel_cash_out_reverses_balances():
async def test_edit_cash_out_before_close():
async def test_edit_cash_out_after_close_raises():
async def test_delete_cash_out_before_close():
async def test_delete_cash_out_after_close_raises():
async def test_cash_out_paid_by_participant():
    """Payer must be a participant"""
```

**GREEN**:
- `services/cash_outs/service.py` — depends on `SplitStrategy` protocol
- `routers/cash_outs.py` — all endpoints
- `schemas/cash_out.py`

**REFACTOR**: Balance update logic extracted to `services/members/balance.py`

---

### Step 9: Balance Service (DDD: `services/members/balance.py`)

**RED**:
```python
# tests/test_balance.py
async def test_recalculate_balance_from_payments():
async def test_recalculate_balance_includes_cash_outs_as_payer():
async def test_recalculate_balance_includes_cash_outs_as_participant():
async def test_recalculate_balance_includes_transfers():
async def test_recalculate_balance_negative():
async def test_recalculate_balance_full_example():
    """Register sequence: payment 500k, cash_out 300k (3 people equal, user paid)"""
async def test_balance_zero_with_no_activity():
```

**GREEN**: Pure function that queries all relevant tables and computes balance

**REFACTOR**: Ensure idempotent — calling multiple times same result

---

### Step 10: Activity Log Service
**RED**:
```python
# tests/test_activity_logs.py
async def test_log_created_action():
async def test_log_includes_changes_diff():
async def test_list_activity_paginated():
async def test_activity_filtered_by_tenant():
```

**GREEN**: `shared/activity.py` — utility called by all services on mutations

---

### Step 11: Transfer Service (DDD: `services/transfers/`)

**RED**:
```python
# tests/test_transfers.py
async def test_create_transfer_updates_balances():
async def test_create_transfer_same_person_raises():
async def test_delete_transfer_reverses_balances():
async def test_list_transfers_by_tenant():
```

**GREEN**: `services/transfers/service.py`, `routers/transfers.py`

---

### Step 12: Reporting Service (DDD: `services/reporting/`)

**12a. Debt simplification**

**RED**:
```python
# tests/test_debt.py
def test_simplify_no_debts():
def test_simplify_simple_chain():
    """A owes B 50k, B owes C 50k → A owes C 50k"""
def test_simplify_complex():
def test_simplify_settled():
    """All balanced → no transactions"""
```

**GREEN**: `services/reporting/debt.py` — pure algorithm

**12b. Reports**

**RED**:
```python
# tests/test_reports.py
async def test_summary_totals_by_category():
async def test_monthly_breakdown():
async def test_debt_report():
async def test_export_csv():
```

**GREEN**: `services/reporting/service.py`, `services/reporting/export.py`, `routers/reports.py`

---

### Step 13: Notification Service (DDD: `services/notifications/`)

**RED**:
```python
# tests/test_notifications.py
async def test_create_notification():
async def test_notification_on_cash_out_close():
async def test_notification_on_payment_received():
async def test_mark_notification_read():
async def test_mark_all_read():
async def test_list_unread_notifications():
```

**GREEN**:
- `services/notifications/protocols.py` — `NotificationChannel` protocol
- `services/notifications/in_app.py` — DB-backed implementation
- `services/notifications/service.py`
- `routers/notifications.py`

---

### Step 14: Recurring Cash Out Service (DDD: `services/recurring/`)

**RED**:
```python
# tests/test_recurring.py
async def test_create_recurring():
async def test_toggle_pause_resume():
async def test_next_run_calculated():
async def test_execute_recurring_creates_cash_out():
```

**GREEN**: `services/recurring/service.py`, `routers/recurring.py`

---

### Step 15: Cash Out Notes

**RED**:
```python
# tests/test_cash_out_notes.py
async def test_add_note():
async def test_list_notes():
async def test_delete_note():
```

**GREEN**: Integrated into cash_outs service, `routers/cash_outs.py` extended

---

### Step 16: Next.js Frontend
**No backend TDD** — UI implementation
- Next.js project setup with Tailwind + GSAP + shadcn/ui
- Auth pages (login, register)
- Dashboard with GSAP animations
- Members list with balance badges
- Cash out creation with split form
- Cash out detail with participant breakdown
- Transfer form
- Reports page with charts
- Settings page (invite code, group management)
- API client with JWT auth

---

### Step 17: Integration Tests + Coverage
- End-to-end API test suite with httpx + test database
- Webhook simulation tests per provider
- Balance consistency tests (mutations never break invariants)
- Tenant isolation tests (data never leaks across tenants)
- Target: 80%+ coverage

---

## Dependency Graph (what blocks what)

```
Step 1 (scaffold)
 └→ Step 2 (base repo)
     └→ Step 3 (models + migration)
         ├→ Step 4 (auth)
         │   └→ Step 5 (tenants)
         │       └→ Step 6 (members)
         │           ├→ Step 7 (payments)
         │           ├→ Step 8 (cash outs)
         │           │   └→ Step 9 (balance) — also depends on 7
         │           └→ Step 10 (activity logs)
         ├→ Step 11 (transfers) — depends on 9
         ├→ Step 12 (reporting) — depends on 9
         ├→ Step 13 (notifications) — depends on 8
         └→ Step 14 (recurring) — depends on 8
Step 15 (notes) — depends on 8
Step 16 (frontend) — depends on all backend
Step 17 (integration tests) — depends on all
```

Steps 7 and 8 can run in parallel after Step 6.
Steps 11, 12, 13, 14 can run in parallel after Step 9.
