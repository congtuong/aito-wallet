---
phase: 5
title: Frontend Guest Badge
status: draft
depends-on: [2]
---

# Phase 5 — Frontend Guest Badge

## Goal

Members list shows a "Guest" badge for rows where `user_id IS NULL`.
Members with `user_id` set and a `pin_hash` set show a tiny key icon
(optional secondary surface).

## TDD red

`frontend/app/(app)/t/[tenantId]/members/__tests__/members-list.test.tsx`:

- Member with `user_id=null` → renders `<GuestBadge />` with `data-testid="guest-badge"`
- Member with `user_id=uuid` → no `data-testid="guest-badge"`
- Member with `user_id=uuid` + `pin_hash set` → renders key icon next to name
  (`data-testid="member-has-pin"`)
- Member with `user_id=null` + `pin_hash null` → no badge (orphan data;
  defensive — should never exist post-Phase 2)

## TDD green

### `frontend/components/members/GuestBadge.tsx` (new)

```tsx
"use client";

import { useI18n } from "@/lib/i18n";

export function GuestBadge() {
  const t = useI18n();
  return (
    <span
      data-testid="guest-badge"
      className="inline-flex items-center rounded-full bg-amber-100 px-2 text-xs font-medium text-amber-800"
    >
      {t("members.guest")}
    </span>
  );
}
```

### `frontend/components/members/MemberListItem.tsx` (modify)

Read `Member.user_id` and `Member.pin_hash` from the response schema.
Render `<GuestBadge />` when `user_id == null`. Render key icon when
`pin_hash != null`.

```tsx
import { GuestBadge } from "./GuestBadge";

export function MemberListItem({ member }: { member: Member }) {
  return (
    <div className="...">
      <span>{member.name}</span>
      {member.user_id == null && <GuestBadge />}
      {member.pin_hash != null && <PinIcon data-testid="member-has-pin" />}
    </div>
  );
}
```

### `frontend/lib/api.ts` types

`Member` type adds optional `pin_hash: string | null` to surface the
alternate-auth marker to the UI. Backward-compatible (existing rows
have `null`).

### `frontend/lib/i18n/locales/{en,vi}/members.ts`

```typescript
guest: "Guest",
hasPin: "PIN login enabled",
```

## Refactor

- If the existing members list uses a different component name, find
  it via `ls frontend/app/(app)/t/[tenantId]/members/` and adjust.
- Badge styling tokens come from `@/components/ui` if a Badge primitive
  exists; otherwise the inline class is fine.

## Verification

- `cd frontend && bun test frontend/app/(app)/t/[tenantId]/members/__tests__`
- `cd frontend && bun test` — full suite green
- `cd frontend && bun run lint` — zero errors

## Done when

- Tests green
- Members list visually shows badge for ghost rows
- Commit: `feat(frontend): Guest badge for ghost members in members list`