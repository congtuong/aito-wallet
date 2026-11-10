# QrModal

## Overview
Shared QR-payment dialog primitive used by the settlement and simple-transfer
flows. It renders the title, optional description, VND amount, recipient, the
QR canvas generated client-side from a payload, an optional bank-info block, and
a caller-supplied footer slot.

## Interface
- `QrModalProps` — `open`, `onOpenChange`, `title`, optional `description`,
  optional `amount` (integer VND), optional `recipient` (`{ name, subtitle? }`),
  required `qrPayload`, optional `bankInfo` (`{ bankName?, accountNumber?,
  accountHolder? }`), optional `footer` slot, optional `variant`
  (`"default" | "compact"`).
- `QrModal` — the dialog component.
- `index.ts` — re-exports the module (`export * from './qr-modal'`).

## Invariants
- `qrPayload` is required; an empty string renders a placeholder instead of a
  QR canvas — the modal never renders a broken image.
- The QR image is regenerated whenever `qrPayload` changes, and an in-flight
  generation is cancelled when the payload changes again (stale results must not
  overwrite a newer QR).
- The QR stays high contrast: the `--foreground` / `--background` token pair is
  resolved out of the CSS cascade and flattened dark-first, because the
  `qrcode` library rasterises the colour itself and cannot parse `var()`.
- `amount` is an integer VND value and is rendered through `formatVnd` — never
  with inline formatting.
- The modal is controlled: it closes only through `onOpenChange(false)`.
- The footer slot is the caller's responsibility for the confirm / send-request
  actions.

## Side Effects
- Renders through the finance `Dialog` primitive, i.e. portalled with focus
  trapping and `Escape`-to-close.
- Calls `QRCode.toDataURL` in the browser to rasterise the QR payload into a
  data URL; this is CPU work on the client and happens once per payload change.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
