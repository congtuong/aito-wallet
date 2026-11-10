# Finance Hooks

## Overview
The shared pagination hook for the finance feature's paged lists (activity,
recurring expenses, settlement batches).

## Interface
- `usePaginatedData<T>(options)` — options: `fetcher: (page, pageSize) =>
  Promise<PaginatedData<T>>`, optional `pageSize` (default `10`), optional
  `deps` (extra dependency keys).
- Return value: `items`, `totalPages`, `loading`, `page`, `pageSize`, `setPage`,
  `setPageSize`, `refresh`.

## Invariants
- `page` is 1-based and `pageSize` defaults to `10`.
- `loading` is flipped to `true` synchronously inside the effect, never during
  render — a render-phase update can be dropped under React 19 concurrent
  rendering, which would leave the list looking "done" while a refetch is
  actually in flight.
- An in-flight request is cancelled when `page`, `pageSize`, `refreshKey`, or a
  consumer-supplied dependency changes; a stale response must never overwrite a
  newer one.
- A failed fetch clears the items and the page count rather than leaving stale
  data on screen.
- The fetcher is captured in a ref so a new inline function identity does not
  trigger a refetch on every render; the `deps` array is the sanctioned way to
  declare "refetch when this changes".
- `refresh()` re-runs the current query without changing the page.

## Side Effects
- Invokes the caller-supplied `fetcher`, which issues an HTTP request through
  the shared API client.
- No local storage writes.

## Verification
- Run: `cd frontend && bun test`
