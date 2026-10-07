# Phase 10 — Local Cache (Offline Read) + Ghost On-ramp (6-char Invite)

**Goal**: Recent data survives offline. Ghosts join via 6-char code, no full account required.

**Skills invoked**:
- `ak-react-best-practices` (`rules/client-swr-dedup.md`, `rules/js-cache-storage.md` — TTL cache patterns)
- `ak-frontend-development` (fetch + cache hook patterns)

**Files touched**: ~6 FE + ~3 BE. Net LOC +200.

---

## Tasks

### T10.1 — `useCachedFetch` hook

`frontend/lib/hooks/use-cached-fetch.ts`:

```typescript
"use client";
import { useEffect, useState } from "react";

const TTL = 60_000; // 60s
const store = new Map<string, { ts: number; data: unknown }>();

export function useCachedFetch<T>(url: string): { data: T | null; isLoading: boolean; refresh: () => void } {
  const [data, setData] = useState<T | null>(() => (store.get(url)?.data as T) ?? null);
  const [isLoading, setLoading] = useState(!store.get(url));

  useEffect(() => {
    fetch(url).then((r) => r.json()).then((d) => {
      store.set(url, { ts: Date.now(), data: d });
      setData(d);
      setLoading(false);
    });
  }, [url]);

  return { data, isLoading, refresh: () => setLoading(true) };
}
```

Add stale-check:

```typescript
function getCachedOrStale(url: string) {
  const entry = store.get(url);
  if (!entry) return undefined;
  return Date.now() - entry.ts < TTL ? entry.data : entry.data; // even stale, return
}
```

### T10.2 — Apply to dashboard hook

`useTenantDashboardData` uses `useCachedFetch` for sub-requests. First load: shows cached instantly, then refreshes. Big perceived performance win.

### T10.3 — 6-char invite code join

Backend: `backend/app/api/groups.py`:

```python
@router.post("/groups/join-by-code", response_model=GroupJoinResponse)
async def join_by_code(code: str = Body(..., embed=True), db: Session = Depends(get_db)):
    if len(code) != 6:
        raise HTTPException(400, "Code must be 6 chars")
    tenant = db.query(Tenant).filter(Tenant.invite_code == code.upper()).first()
    if not tenant:
        raise HTTPException(404, "Invalid code")
    # create ghost member
    ghost = Member(tenant_id=tenant.id, role="ghost", display_name=f"Guest-{code[:3]}")
    db.add(ghost)
    db.commit()
    return GroupJoinResponse(tenant_id=tenant.id, member_id=ghost.id)
```

### T10.4 — Generate invite codes

`backend/app/models/tenant.py`:

```python
import secrets
def make_invite_code() -> str:
    return "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
```

Migration: `ALTER TABLE tenants ADD COLUMN invite_code VARCHAR(6) UNIQUE`. Backfill existing tenants.

### T10.5 — Frontend join page

`frontend/app/(app)/join/page.tsx`:

```tsx
"use client";
import { useState } from "react";

export default function JoinPage() {
  const [code, setCode] = useState("");
  return (
    <div className="max-w-md mx-auto py-12 px-4 space-y-4">
      <h1 className="text-xl font-semibold text-center">{t("join.title")}</h1>
      <p className="text-sm text-muted-foreground text-center">{t("join.help")}</p>
      <input
        value={code}
        onChange={(e) => setCode(e.target.value.toUpperCase().slice(0, 6))}
        className="w-full text-center text-2xl font-mono tracking-widest p-3 border rounded-md"
        placeholder="ABC123"
        autoFocus
      />
      <button onClick={() => joinByCode(code)} disabled={code.length !== 6} className="w-full py-3 bg-primary text-primary-foreground rounded-md">
        {t("join.button")}
      </button>
    </div>
  );
}
```

### T10.6 — Tests

`useCachedFetch.test.ts`: cache hit returns instant. Backend test: code join creates ghost.

---

## Verification

- [ ] Hook caches first fetch, instant on re-mount within TTL
- [ ] Backend endpoint accepts 6-char code, returns tenant + ghost member
- [ ] Migration applied: all tenants have invite_code
- [ ] `/join` page: type code, button enables at 6 chars, navigates to tenant
- [ ] `uv run pytest backend/` + `bun test` pass

## Done when

Dashboard renders instantly from cache on revisit. Ghosts can join via code with no full account creation.

Phase 11 (empty states) finalizes polish.
