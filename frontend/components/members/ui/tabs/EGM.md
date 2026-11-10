# Tabs

## Overview
Tabbed-navigation primitive used by the members feature (member detail
tabs). It wraps `@radix-ui/react-tabs` and applies the shared surface styling to
the list, the triggers, and the content panels.

## Interface
- `Tabs` — the Radix `Tabs.Root` re-export; owns the controlled/uncontrolled
  selected tab.
- `TabsList` — the container for the triggers.
- `TabsTrigger` — a single tab button.
- `TabsContent` — the panel associated with a trigger.
- `index.ts` — re-exports the module (`export * from './tabs'`).

## Invariants
- `TabsList`, `TabsTrigger`, and `TabsContent` are forwarded refs so Radix can
  wire the ARIA relationships between trigger and panel.
- The active-trigger surface (`data-[state=active]`) is defined by the base
  classes; callers must not restyle it inline.
- `TabsContent` is unmounted by Radix unless `forceMount` is set — a tab panel
  that must keep its state across switches needs `forceMount`.
- `className` is merged through `cn` for each part.

## Side Effects
- Radix manages the selected-tab state and the `aria-selected` /
  `aria-controls` wiring between triggers and panels.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
