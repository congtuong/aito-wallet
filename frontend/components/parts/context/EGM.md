# Quick Action Context

## Overview
The context that drives the quick-action overlay — the multi-purpose surface
used to create an expense, add a member, top up, or transfer without leaving
the current page.

## Interface
- `ActionType` — the quick-action mode: `"none" | "expense" | "member" |
  "topup" | "transfer"`.
- `QuickActionProvider` — provider component.
- `useQuickAction()` — returns `{ isOpen, activeType, open, close }`; throws when
  used outside the provider.

## Invariants
- The overlay has exactly one active mode at a time; `activeType` and `isOpen`
  are always set together by `open`.
- `open()` without an argument resets the mode to `"none"`, which is the neutral
  state the overlay renders when no specific form is selected.
- `close()` clears the open flag but intentionally keeps the last
  `activeType`, so the overlay can animate back to the card grid instead of
  snapping.
- `useQuickAction` throws when used outside a `QuickActionProvider` — a missing
  provider is a wiring bug, not a state to degrade into.

## Side Effects
- None beyond React state. The provider holds no network, storage, or DOM side
  effects; the overlay component that consumes it performs the API work.

## Verification
- Run: `cd frontend && bun test`
