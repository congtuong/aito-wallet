# Textarea

## Overview
Multi-line text input primitive for the events feature. A thin styled wrapper
over the native `<textarea>` element, following the same `cn` composition rule
as the other form primitives in this tree.

## Interface
- `TextareaProps` — props contract; extends the native textarea attribute set.
- `Textarea` — the styled `<textarea>` element.
- `index.ts` — re-exports the module (`export * from './textarea'`).

## Invariants
- The component renders a real `<textarea>` so native behaviour (spellcheck,
  caret, keyboard) is preserved; it is not a `div` with `contentEditable`.
- `className` is merged with the base classes through `cn`, so a caller can
  override any default without losing the rest.
- Placeholder, `disabled`, and `aria-*` attributes pass straight through to the
  DOM node.
- The primitive holds no internal state — the value is fully controlled by the
  parent.

## Side Effects
- None. No state, no effects, no data access.

## Verification
- Run: `cd frontend && bun test`
