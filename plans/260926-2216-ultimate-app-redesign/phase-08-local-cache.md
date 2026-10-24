# Phase 8 — Local Cache + Offline-First

**Goal**: Persist tenant/member lists locally. Show stale data immediately, revalidate.

**Files touched**: ~4. Net LOC +80.

**Reference**: research-260926-2216 §Pattern 7 (local cache).

---

## Tasks

### T8.1 — Audit existing `lib/context/storage.ts`

```bash
wc -l frontend/lib/context/storage.ts
cat frontend/lib/context/storage.ts
```

Confirm what's already persisted (likely theme, locale, last tenant).

### T8.2 — Extend with entity cache

Add to `frontend/lib/context/storage.ts`:

```typescript
// Cache entity collections in localStorage with TTL.
const TTL_MS = 5 * 60 * 1000;  // 5 min

interface CacheEntry<T> {
  data: T;
  fetchedAt: number;
}

export function cacheGet<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(`cache:${key}`);
    if (!raw) return null;
    const entry = JSON.parse(raw) as CacheEntry<T>;
    if (Date.now() - entry.fetchedAt > TTL_MS) return null;
    return entry.data;
  } catch {
    return null;
  }
}

export function cacheSet<T>(key: string, data: T): void {
  try {
    const entry: CacheEntry<T> = { data, fetchedAt: Date.now() };
    localStorage.setItem(`cache:${key}`, JSON.stringify(entry));
  } catch {
    // quota exceeded, ignore
  }
}

export function cacheInvalidate(key: string): void {
  try {
    localStorage.removeItem(`cache:${key}`);
  } catch {
    // ignore
  }
}
```

### T8.3 — Wrap API calls in `useCachedFetch()` hook

`frontend/lib/hooks/use-cached-fetch.ts`:

```typescript
import { useEffect, useState } from "react";
import { cacheGet, cacheSet } from "@/lib/context/storage";

interface State<T> {
  data: T | null;
  isLoading: boolean;
  error: Error | null;
}

export function useCachedFetch<T>(
  key: string,
  fetcher: () => Promise<T>,
  deps: unknown[] = [],
): State<T> & { refresh: () => void } {
  const [state, setState] = useState<State<T>>(() => ({
    data: cacheGet<T>(key),
    isLoading: !cacheGet<T>(key),
    error: null,
  }));

  const load = async () => {
    setState((s) => ({ ...s, isLoading: true }));
    try {
      const data = await fetcher();
      cacheSet(key, data);
      setState({ data, isLoading: false, error: null });
    } catch (error) {
      setState((s) => ({ ...s, isLoading: false, error: error as Error }));
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { ...state, refresh: load };
}
```

### T8.4 — Apply to high-traffic queries

In `useTenantDashboardData()` (from P2), wrap each API call:

```typescript
const tenants = useCachedFetch(`tenants:${user.id}`, () => tenantApi.list(), [user.id]);
const members = useCachedFetch(`members:${tenantId}`, () => memberApi.list(tenantId), [tenantId]);
// ...
```

Show stale data on first paint, revalidate in background.

### T8.5 — Invalidate cache on mutation

After successful `cashOutApi.create`, `transferApi.create`, etc.:

```typescript
import { cacheInvalidate } from "@/lib/context/storage";
cacheInvalidate(`cashOuts:${tenantId}`);
cacheInvalidate(`transfers:${tenantId}`);
```

Add to mutation wrappers in `lib/api.ts` or via a hook `useApiMutation()`.

### T8.6 — Add storage tests

`frontend/lib/context/storage.test.ts`: cache hit, miss, TTL expiry, quota error.

---

## Verification

- [ ] `bun test` passes
- [ ] Manual: dashboard loads instantly on second visit (cached)
- [ ] Manual: record expense → cache invalidates → dashboard refreshes
- [ ] localStorage usage stays under 5MB (sanity check)

## Done when

Dashboard renders cached data in <100ms on revisit. Mutations invalidate.

Phase 9 (ghost on-ramp) builds on tenant caching.
