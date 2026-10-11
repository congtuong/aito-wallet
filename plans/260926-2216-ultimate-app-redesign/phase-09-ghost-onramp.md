# Phase 9 — Ghost / Invite-Code On-Ramp

**Goal**: Make ghost flow primary. 6-char code → join instantly without account.

**Files touched**: ~6 FE, ~2 BE. Net LOC +120.

**Reference**: research-260926-2216 §Pattern 9 (Splid "fastest on-ramp").

---

## Tasks

### T9.1 — Audit existing ghost flow

```bash
cat frontend/app/(public)/t/[tenantId]/share/page.tsx
cat frontend/app/(public)/t/[tenantId]/share/dashboard/page.tsx
grep -rn "ghost" frontend/components/ghost/
```

Confirm ghost portal already exists. Goal: surface it more prominently + add code-based join.

### T9.2 — Add invite-code endpoint (backend, minimal)

`backend/app/routers/invites.py` (new) or extend `tenants.py`:

```python
@router.post("/invites/{code}/join", response_model=JoinResponse)
async def join_by_code(code: str, db: AsyncSession = Depends(get_db)):
    """Join a tenant by 6-char invite code without account creation.

    Returns a ghost session token + tenant info.
    """
    tenant = await tenant_repo.find_by_invite_code(db, code.upper())
    if not tenant:
        raise HTTPException(404, "Invalid invite code")
    ghost_member = await member_repo.create_ghost(db, tenant.id)
    return JoinResponse(tenant_id=tenant.id, ghost_token=ghost_member.session_token)
```

Backend already has `Tenant.invite_code` per `tenants` router. Verify.

### T9.3 — Add invite-code UI to login page

`frontend/app/(auth)/login/page.tsx` — add "Or join with code" section:

```tsx
<div className="mt-6 border-t pt-6">
  <p className="text-sm text-muted-foreground mb-2">Có mã mời? Vào nhóm ngay</p>
  <form onSubmit={handleJoinByCode} className="flex gap-2">
    <Input
      value={inviteCode}
      onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
      placeholder="MÃ 6 KÝ TỰ"
      maxLength={6}
      className="font-mono uppercase"
    />
    <Button type="submit" disabled={inviteCode.length !== 6}>Vào</Button>
  </form>
</div>
```

### T9.4 — Add 6-char code generation (tenant creation)

`backend/app/routers/tenants.py` on create:

```python
import secrets, string
invite_code = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
# Persist on tenant row
```

Display invite code on tenant settings + dashboard share button.

### T9.5 — Promote ghost flow on dashboard

In dashboard quick actions (P4), add:

```tsx
{ id: "invite", icon: UserPlus, label: t("dashboard.actions.invite"), onClick: () => openInviteSheet() }
```

Invite sheet shows: 6-char code, copy link, QR for the code.

### T9.6 — Add ghost dashboard upgrade CTA

`frontend/app/(public)/t/[tenantId]/share/dashboard/page.tsx`:

Strengthen the existing "Quick Sign-Up Card" — surface upgrade CTA as a top banner rather than buried card.

### T9.7 — Add invite-code tests

Backend: `tests/routers/test_invites.py` (join flow, invalid code, expired code).
Frontend: component test for code input + validation.

---

## Verification

- [ ] `bun test` passes
- [ ] `uv run pytest backend/` passes
- [ ] Manual: open login page → see "Có mã mời?" section → enter 6-char code → land in ghost dashboard
- [ ] Manual: tenant admin sees 6-char code on settings
- [ ] G1 partial: new user joins group in <30s without signup

## Done when

Code-based join works end-to-end. Ghost flow is primary onboarding path. Account creation is upgrade option.

Phase 10 (empty states) polishes final UX details.
