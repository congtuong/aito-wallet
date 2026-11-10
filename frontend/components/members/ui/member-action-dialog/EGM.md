# MemberActionDialog

## Overview
Shared shell for member-action confirmation dialogs (restore, merge, and other
destructive member operations). It wraps the finance `Dialog` primitive with a
title/description header, an optional icon, a children slot for body content
(preview rows, form fields, warnings), and a footer with cancel and confirm
buttons.

## Interface
- `MemberActionDialogProps` — `open`, `onOpenChange`, `title`, `description`,
  `confirmLabel`, optional `cancelLabel`, `onConfirm`, optional `isPending`,
  optional `confirmDisabled`, optional `tone` (`"default" | "destructive"`),
  optional `icon` (a `LucideIcon`), optional `children`.
- `MemberActionDialog` — the dialog shell component.

## Invariants
- The dialog is fully controlled: `open` and `onOpenChange` come from the
  parent; the component never closes itself except by invoking `onOpenChange`.
- `title` and `description` are required so the dialog always announces both a
  title and a description.
- `confirmDisabled` disables the confirm action when a prerequisite is unmet
  (for example a selection gate); `isPending` reflects the in-flight request.
  The two flags are independent and may be applied together.
- `tone="destructive"` applies destructive styling to the confirm button —
  destructive member operations must opt in explicitly.
- The confirm handler may be async (`() => void | Promise<void>`); the shell
  renders a spinner while `isPending` is true.
- All user-visible strings come from the caller (and are usually supplied
  through the locale context by the calling form). The one exception is the
  cancel label: when the caller omits `cancelLabel` the dialog falls back to the
  shared `common.cancel` string from the locale context.

## Side Effects
- Renders a portalled modal with focus trapping and `Escape`-to-close.
- `onConfirm` is invoked on the confirm action; the shell itself performs no
  network calls — the caller's handler owns the request.

## Verification
- Run: `cd frontend && bun test`
