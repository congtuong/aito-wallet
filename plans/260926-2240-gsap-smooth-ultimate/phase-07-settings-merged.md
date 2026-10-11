# Phase 7 — Settings: Single page, 4 tabs, GSAP slide-fade

**Goal**: Extract Group/AI/Telegram/Danger sections from `settings/page.tsx` (single file) → internal 4 tabs with TabTransition. **No sub-route files exist** (per validation decision 3) — internal split only. Also wire 4 untracked model files.

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §1 stagger for tab transitions)
- `ak-react-best-practices` (`rules/rendering-activity.md` — `<Activity>` per tab prevents re-mount when switching back to AI/Danger)
- `ak-frontend-development` (model integration patterns for bank_config/settlement/transfer)

**Files touched**: ~8. 1 settings file shrunk, 4 view components added.

---

## Tasks

### T7.1 — Read `settings/page.tsx` and identify 4 sections

```bash
wc -l frontend/app/\(app\)/t/\[tenantId\]/settings/page.tsx
```

Read the file. Identify Group / AI / Telegram / Danger sections (likely marked with comments or distinct JSX blocks). Note: there are NO sub-routes to delete — only the single file exists.

---

## Tasks

### T7.1 — Delete sub-route files

```bash
git rm frontend/app/\(app\)/t/\[tenantId\]/settings/group/page.tsx
git rm frontend/app/\(app\)/t/\[tenantId\]/settings/ai/page.tsx
git rm frontend/app/\(app\)/t/\[tenantId\]/settings/telegram/page.tsx
git rm frontend/app/\(app\)/t/\[tenantId\]/settings/danger/page.tsx
```

### T7.2 — Settings page with 4 tabs

`frontend/app/(app)/t/[tenantId]/settings/page.tsx`:

```tsx
"use client";
import { useState } from "react";
import { TabTransition } from "@/components/motion/TabTransition";
import { SettingsGroupView } from "@/components/settings/SettingsGroupView";
import { SettingsAiView } from "@/components/settings/SettingsAiView";
import { SettingsTelegramView } from "@/components/settings/SettingsTelegramView";
import { SettingsDangerView } from "@/components/settings/SettingsDangerView";

type TabKey = "group" | "ai" | "telegram" | "danger";
const ORDER: TabKey[] = ["group", "ai", "telegram", "danger"];

export default function SettingsPage() {
  const [tab, setTab] = useState<TabKey>("group");
  const prev = useRef<TabKey>("group");
  const direction = ORDER.indexOf(tab) >= ORDER.indexOf(prev.current) ? "forward" : "back";

  return (
    <div className="max-w-3xl mx-auto px-4 py-6 space-y-4">
      <h1 className="text-lg font-semibold">{t("settings.title")}</h1>

      <div className="flex gap-1 border-b overflow-x-auto">
        {ORDER.map((k) => (
          <button
            key={k}
            onClick={() => setTab(k)}
            className={`px-4 py-2 text-sm font-medium whitespace-nowrap ${tab === k ? "border-b-2 border-primary" : "text-muted-foreground hover:text-foreground"}`}
          >
            {t(`settings.tabs.${k}`)}
          </button>
        ))}
      </div>

      <TabTransition tabKey={tab} direction={direction}>
        {tab === "group" && <SettingsGroupView />}
        {tab === "ai" && <SettingsAiView />}
        {tab === "telegram" && <SettingsTelegramView />}
        {tab === "danger" && <SettingsDangerView />}
      </TabTransition>
    </div>
  );
}
```

### T7.3 — Extract 4 settings views

Move contents from deleted route files to:
- `SettingsGroupView.tsx` (tenant info, members, currency) ~80 LOC
- `SettingsAiView.tsx` (language, default split mode, agent persona) ~80 LOC
- `SettingsTelegramView.tsx` (bot link, conversation config) ~100 LOC
- `SettingsDangerView.tsx` (delete group, export data) ~80 LOC

### T7.4 — Tab default from URL

Read `?tab=telegram` → `setTab("telegram")` on mount. Each view anchorable.

### T7.5 — Wire 4 untracked files (T0.3 found them):

- `agents/app/models/bank_config.py` → referenced in `SettingsTelegramView` for bot config UI
- `agents/app/models/settlement.py` → referenced in `SettingsGroupView` for settlement toggles
- `agents/app/models/transfer.py` → referenced in `SettingsGroupView` for transfer default
- `agents/app/telegram_bot/manual_commands.py` → wired into `bot.py` (per validation decision 4; see P9 T9.5)

Test: each model `import agents.app.models.<file>` resolves; `manual_commands` registers in `bot`.

### T7.6 — Tests

`SettingsGroupView.test.tsx`: tabs render + switching. Untracked files import test (smoke).

---

## Verification

- [ ] 4 sub-route files deleted
- [ ] `wc -l settings/page.tsx` ≤ 80
- [ ] Tab switching animates direction-aware
- [ ] `?tab=` deep-link works
- [ ] All 4 untracked files wired or removed
- [ ] `bun test` + lint + tests for backend models pass
- [ ] `uv run pytest agents/` + `mcp/` pass

## Done when

Settings is one page with 4 tabs sliding smoothly. Untracked model files integrated or removed.

Phase 8 (notifications) follows same pattern.
