---
phase: 5b
title: Admin Reset PIN
status: draft
depends-on: [2, 5]
---

# Phase 5b — Admin Reset PIN

## Goal

Admin-only endpoint `POST /api/tenants/{tid}/members/{mid}/reset-pin` that
generates a new 6-digit PIN for a member row, bumps `auth_version`,
writes an audit log entry. The new PIN is returned to the admin **once**
in the response; the admin shares it out-of-band. Members list page gains
a `Reset PIN` button (the only admin-side ghost-management action).

## TDD red

`backend/tests/test_admin_pin_reset.py`:

- Admin role required; `member` role → 403
- Cross-tenant call → 404
- Generates new 6-digit PIN; returns plaintext in response body
- Sets `pin_hash = bcrypt(new_pin)`, `pin_disabled_at = NULL`,
  `auth_version += 1`
- Audit log row `pin_reset` with `member_id`, `actor_id`, `member_id`
- Old ghost JWT (`member_auth_version = old`) fails on next request →
  401 "Member session invalidated"
- Refresh token from before reset, when used to mint a new access token,
  fails (refresh handler verifies `member_auth_version`) → 401

`frontend/app/(app)/t/[tenantId]/members/__tests__/reset-pin.test.tsx`:

- `Reset PIN` button visible on every member row (real-user too — admin
  may rotate any member's PIN)
- Click button → confirmation modal ("Are you sure? Old PIN stops working
  immediately.")
- Confirm → POST `/api/tenants/{tid}/members/{mid}/reset-pin` → success
  modal displays the PIN with copy-to-clipboard button
- Cancel → no API call, modal closes

## TDD green

### `backend/app/services/auth/pin_reset.py` (new)

```python
"""Service-layer PIN reset for admins.

Generates a new 6-digit PIN, hashes with bcrypt, clears pin_disabled_at,
bumps auth_version, writes audit log. Returns the plaintext PIN to the
caller; caller (admin) is responsible for delivering it to the member.
"""
from __future__ import annotations

import secrets
import uuid

import bcrypt
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import hash_password
from app.models.tenant_member import TenantMember
from app.shared.activity import log_activity
from app.shared.repository import SQLAlchemyRepository
from app.shared.time import now_utc


class PinResetService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.member_repo = SQLAlchemyRepository(TenantMember, db)

    async def reset(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> str:
        member = await self.member_repo.get_by_id(member_id)
        if member is None or member.tenant_id != tenant_id:
            raise ValueError("Member not found")

        # 6-digit PIN via secrets.SystemRandom (non-bias-prone)
        new_pin = f"{secrets.randbelow(1_000_000):06d}"
        member.pin_hash = hash_password(new_pin)
        member.pin_disabled_at = None
        member.auth_version = (member.auth_version or 0) + 1
        await self.db.flush()

        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_id,
            action="pin_reset",
            entity_type="member",
            entity_id=member.id,
            changes={"auth_version": member.auth_version},
        )

        return new_pin
```

### `backend/app/routers/members.py` (modify)

Add route guarded by `get_admin_member`:

```python
@router.post("/{member_id}/reset-pin", response_model=ResetPinResponse)
async def reset_pin(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    service = PinResetService(db)
    new_pin = await service.reset(
        tenant_id=tenant_id,
        member_id=member_id,
        actor_id=admin_member.user_id or admin_member.id,
    )
    return ResetPinResponse(member_id=member_id, pin=new_pin)
```

`ResetPinResponse` schema in `backend/app/schemas/member.py`:

```python
class ResetPinResponse(BaseModel):
    member_id: uuid.UUID
    pin: str  # plaintext; admin-only, single delivery
```

### `frontend/components/members/ResetPinButton.tsx` (new)

```tsx
"use client";

import { useState } from "react";
import gsap from "gsap";
import { useGsapContext } from "@/lib/motion/gsap-context";
import { D, E, PRESETS, STAGGER } from "@/lib/motion/tokens";
import { useI18n } from "@/lib/i18n";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { toast } from "@/lib/toast";

export function ResetPinButton({
  tenantId,
  memberId,
  memberName,
}: {
  tenantId: string;
  memberId: string;
  memberName: string;
}) {
  const t = useI18n();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [newPin, setNewPin] = useState<string | null>(null);

  // Modal entrance: backdrop fade + dialog rise + body content stagger.
  const dialogRef = useGsapContext(() => {
    if (!confirmOpen && !newPin) return;
    gsap.from("[data-modal-backdrop]", {
      opacity: 0,
      duration: D.base,
      ease: E.quart,
    });
    gsap.from("[data-modal-dialog]", {
      opacity: 0,
      y: 16,
      scale: 0.98,
      duration: D.layout,
      ease: E.expo,
    });
    gsap.from("[data-modal-dialog] [data-stagger]", {
      opacity: 0,
      y: 8,
      duration: D.base,
      ease: E.expo,
      stagger: STAGGER,
      delay: D.fast,
    });
  }, [confirmOpen, newPin]);

  const handleReset = async () => {
    setSubmitting(true);
    try {
      const result = await api.post<{ member_id: string; pin: string }>(
        `/api/tenants/${tenantId}/members/${memberId}/reset-pin`,
      );
      setNewPin(result.data.pin);
      setConfirmOpen(false);
    } catch (error) {
      toast.error(t("members.resetPin.error"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <Button
        variant="outline"
        size="sm"
        onClick={() => setConfirmOpen(true)}
        data-testid={`reset-pin-${memberId}`}
        onMouseDown={(e) =>
          gsap.fromTo(
            e.currentTarget,
            { scale: 0.96 },
            { ...PRESETS.PRESS, scale: 1 },
          )
        }
      >
        {t("members.resetPin.button")}
      </Button>

      {confirmOpen && (
        <Modal
          ref={dialogRef}
          title={t("members.resetPin.confirmTitle")}
          onClose={() => setConfirmOpen(false)}
        >
          <p data-stagger>{t("members.resetPin.confirmBody", { name: memberName })}</p>
          <div className="flex gap-2 mt-4" data-stagger>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button onClick={handleReset} disabled={submitting}>
              {t("members.resetPin.confirmAction")}
            </Button>
          </div>
        </Modal>
      )}

      {newPin && (
        <Modal
          ref={dialogRef}
          title={t("members.resetPin.successTitle")}
          onClose={() => setNewPin(null)}
        >
          <p data-stagger>{t("members.resetPin.successBody", { name: memberName })}</p>
          <div className="flex items-center gap-2 mt-4" data-stagger>
            <code data-testid="new-pin" data-stagger className="font-mono text-2xl">
              {newPin}
            </code>
            <Button
              data-stagger
              onClick={() => {
                navigator.clipboard.writeText(newPin);
                toast.success(t("members.resetPin.copied"));
              }}
              data-testid="copy-new-pin"
            >
              {t("members.resetPin.copy")}
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}
```

GSAP rules followed:
- `useGsapContext` with `dialogRef` scope; selectors scoped
- All durations/easings from `D`/`E`/`PRESETS` (motion-craft §1/§2)
- Modal entrance: backdrop fade (300ms quart) + dialog rise/scale
  (400ms expo) + body content stagger (40ms per item)
- Button press feedback via `PRESETS.PRESS` on `onMouseDown`
- `ctx.revert()` on unmount via hook cleanup

### `frontend/components/members/MemberListItem.tsx` (modify)

Add `<ResetPinButton />` next to the existing action menu. Only renders
if the current user has admin/owner role on the tenant (read from auth
context).

```tsx
import { ResetPinButton } from "./ResetPinButton";

export function MemberListItem({ member, tenantId, currentMemberRole }) {
  const canManage = currentMemberRole === "admin" || currentMemberRole === "owner";
  return (
    <div>
      <span>{member.name}</span>
      {member.user_id == null && <GuestBadge />}
      {member.pin_hash != null && <PinIcon data-testid="member-has-pin" />}
      {canManage && (
        <ResetPinButton
          tenantId={tenantId}
          memberId={member.id}
          memberName={member.name}
        />
      )}
    </div>
  );
}
```

### `frontend/lib/i18n/locales/{en,vi}/members.ts`

```typescript
resetPin: {
  button: "Reset PIN",
  confirmTitle: "Reset PIN?",
  confirmBody: "Reset PIN for {{name}}? Their current PIN stops working immediately.",
  confirmAction: "Reset",
  successTitle: "New PIN",
  successBody: "Share this PIN with {{name}}. It won't be shown again.",
  copy: "Copy",
  copied: "Copied",
  error: "Failed to reset PIN. Try again.",
},
```

## Refactor

- PinResetService uses `hash_password` from `app/auth/password.py`
  (consistent with `TenantService.create` invite_pin hashing).
- Audit log uses action constant `"pin_reset"`; documented in
  `docs/feature/member-management.md`.

## Verification

- `cd backend && uv run pytest backend/tests/test_admin_pin_reset.py -v`
- `cd backend && uv run pytest --tb=short` — full suite green
- `cd frontend && bun test frontend/app/(app)/t/[tenantId]/members/__tests__/`
- `cd frontend && bun test && bun run lint`

## Done when

- Tests green
- Admin member-detail page renders `Reset PIN` button on every row
- Click → confirm modal → new PIN modal with copy button
- After reset, the member's old PIN no longer works
- Commit: `feat(admin): Reset PIN endpoint + members list button`