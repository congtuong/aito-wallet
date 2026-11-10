# MemberInitialAvatar

## Overview

A tiny initial-circle avatar for members who have no profile image. It renders the first character of the member's name in a coloured circle, and is used in member lists, event voter stacks, and the portal header dropdowns.

## Interface

- `MemberInitialAvatar` — the component (`member-initial-avatar.tsx`).
- `MemberInitialAvatarProps` — props interface (`member-initial-avatar.tsx`):
  - `name?: string | null` — the member's display name.
  - `size?: MemberInitialAvatarSize` — `"sm" | "md" | "lg"`; defaults to `"md"`.
  - `className?: string` — additional classes merged onto the root.
- `MemberInitialAvatarSize` — `"sm" | "md" | "lg"` (`member-initial-avatar.tsx`).
- `export * from './member-initial-avatar'` — the package barrel (`index.ts`).

## Invariants

- The rendered character is the first non-whitespace character of `name`, uppercased. A `null`, `undefined`, empty, or whitespace-only name renders `"?"`.
- Only the first character is ever shown — the avatar is a single glyph by design, not an abbreviation.
- The size classes are fixed per size (`sm` → `h-8 w-8 text-xs`, `md` → `h-10 w-10 text-sm`, `lg` → `h-12 w-12 text-base`) and are applied before the caller's `className`.
- The root is `aria-hidden` — it is decorative, and the member's name must be rendered as text elsewhere for screen readers.
- `cn()` merges the caller's `className` last, so callers can override colour while the sizing utilities remain.

## Side Effects

- None. The component is a pure render: no network calls, no storage access, no timers, no refs.

## Verification

- Run: `cd frontend && bun test`
