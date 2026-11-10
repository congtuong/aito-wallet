# Table

## Overview
Data-table primitive used by the members feature (member list, archive table).
It wraps the native `<table>` elements in a scroll container and applies the
shared table surface styling to each structural part.

## Interface
- `Table` — `<table>` wrapped in a horizontally scrollable `div`.
- `TableHeader` — `<thead>`.
- `TableBody` — `<tbody>`.
- `TableFooter` — `<tfoot>`.
- `TableRow` — `<tr>`.
- `TableHead` — `<th>`.
- `TableCell` — `<td>`.
- `TableCaption` — `<caption>`.
- `index.ts` — re-exports the module (`export * from './table'`).

## Invariants
- Every structural part is a forwarded-ref component over the corresponding
  native element, so refs and native attributes reach the DOM.
- `Table` always renders the scroll wrapper around the `<table>`; consumers must
  not add a second overflow container.
- Row separators and hover surfaces are defined by the base classes; the last
  row in a body must not carry a bottom border.
- `className` is merged through `cn` for every part.

## Side Effects
- None. Pure presentational primitive; no state, no effects, no data access.

## Verification
- Run: `cd frontend && bun test`
