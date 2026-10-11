# Phase 9 — Agent Harness (Intent Classifier + Auth Dedup + Manual Commands)

**Goal**: `/balance`, `/debt`, `/settle` work via Telegram agent. Auth deduped. Untracked `manual_commands` wired.

**Files touched**: ~6. Net LOC −150.

---

## Tasks

### T9.1 — Audit `agents/app/agent/execution/loop.py`

Read 332 LOC. Find duplicated auth checks, retry logic, response post-processing.

### T9.2 — `IntentClassifier` with i18n locale-keyed phrases

`agents/app/agent/intent_classifier.py`:

```python
PHRASES = {
    "balance": {
        "vi": ["số dư", "còn bao nhiêu", "tổng nợ", "bao nhiêu tiền"],
        "en": ["balance", "how much", "total debt", "remaining"],
    },
    "debt": {
        "vi": ["ai nợ", "nợ tôi", "tôi nợ", "công nợ"],
        "en": ["who owes", "owe me", "i owe", "liability"],
    },
    "settle": {
        "vi": ["thanh toán", "trả tiền", "chuyển khoản", "gửi tiền"],
        "en": ["pay", "settle", "transfer", "send"],
    },
}

def classify(message: str, locale: str = "vi") -> str:
    msg = message.lower()
    for intent, locales in PHRASES.items():
        for phrase in locales.get(locale, locales["en"]):
            if phrase in msg:
                return intent
    return "unknown"
```

### T9.3 — Locale-aware confirmation

In `loop.py`:

```python
async def confirm_via_telegram(chat_id: str, intent: str, payload: dict, locale: str = "vi"):
    if intent == "settle":
        if locale == "vi":
            text = f"Xác nhận chuyển {payload['amount']:,}đ cho {payload['to_name']}?"
        else:
            text = f"Confirm paying {payload['amount']:,}đ to {payload['to_name']}?"
        await send_inline_keyboard(chat_id, text, [["yes", "no"]])
    ...
```

### T9.4 — Auth dedup

Extract `tenant_id_for_chat_id(chat_id) -> str` helper into `agents/app/agent/auth.py`. Replace all inline `tenant_id = X` resolutions with `await tenant_id_for_chat_id(...)`.

### T9.5 — Wire `manual_commands.py` into `bot.py` (per validation decision 4)

Confirmed unwired via grep — `manual_commands` not imported in `bot.py`, `handlers.py`, or `__init__.py`. Wire it:

```bash
grep -n "manual_commands" agents/app/telegram_bot/manual_commands.py  # find register fn name
grep -n "from app.telegram_bot\|import" agents/app/telegram_bot/bot.py  # find import site
```

Wire by adding to `agents/app/telegram_bot/bot.py`:

```python
from app.telegram_bot.manual_commands import register as register_manual_commands

# After Application is built:
register_manual_commands(application)
```

This activates `/balance`, `/debt`, `/settle @name` paths that bypass the LLM agent (safe fallback when token budget exhausted). Verify by telegram roundtrip (G4).

### T9.6 — Retry-on-failure smarter fallback

Improve `loop.py` retry to: blind retry once, then ask user to rephrase with locale-aware prompt.

### T9.7 — Tests

`test_intent_classifier.py`: classify 6 sample messages × 2 locales. `test_loop.py`: auth dedup + confirm flow.

---

## Verification

- [ ] `wc -l loop.py` < 250
- [ ] `IntentClassifier` unit tests pass (`vi` + `en` phrases cover all 3 intents)
- [ ] Manual commands wire or remove in bot dispatch
- [ ] Telegram roundtrip: `/balance` returns correct VND in `vi` + `en`
- [ ] `/settle 50000 to Long` → confirmation asks locale-formatted question → confirm/deny
- [ ] `uv run pytest agents/` passes
- [ ] `bun test` (frontend) + `uv run pytest` (mcp + backend) pass

## Done when

Agent harness reliable, locale-aware, auth deduped, manual commands wired.

Phase 10 (cache + ghost on-ramp) adds offline + onboarding polish.
