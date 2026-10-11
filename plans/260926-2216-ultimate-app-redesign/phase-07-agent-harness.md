# Phase 7 — Agent Harness (IntentClassifier, auth dedup, manual_commands wire)

**Goal**: Fix agent confirm detection, dedup auth, wire manual_commands. Backend surgical.

**Files touched**: ~8 agents. Net LOC −150.

**Reference**: brainstorm-260926-2156 §Harness pain points.

---

## Tasks

### T7.1 — Verify pre-conditions (from Phase 0)

```bash
grep -rn "manual_commands" agents/app/telegram_bot/
grep -rn "from app.auth" agents/app/
grep -rn "from app.auth_context" agents/app/
```

Confirm:
- `manual_commands` registered in `bot.py`?
- Which auth module is actually used?

### T7.2 — Extract `IntentClassifier`

Create `agents/app/agent/intent/classifier.py`:

```python
"""Confirm/reject intent classifier. i18n-aware, locale-keyed."""
from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class IntentLabel(str, Enum):
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    UNCLEAR = "unclear"


@dataclass(slots=True)
class IntentResult:
    label: IntentLabel
    confidence: float
    matched_phrase: str | None = None


# Locale-keyed phrase tables. Add new locale = add column.
_PHRASES: dict[str, dict[IntentLabel, list[str]]] = {
    "en": {
        IntentLabel.CONFIRMED: ["yes", "yeah", "okay", "ok", "sure", "do it", "continue", "confirm", "go"],
        IntentLabel.REJECTED: ["no", "nope", "cancel", "stop", "reject", "don't", "skip"],
    },
    "vi": {
        IntentLabel.CONFIRMED: ["đồng ý", "vâng", "có", "ừ", "tiếp tục", "tạo giúp", "ok", "okay"],
        IntentLabel.REJECTED: ["không", "hủy", "thôi", "dừng", "huỷ", "bỏ"],
    },
}


def _normalize(text: str) -> str:
    import unicodedata
    text = text.strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text


def classify(text: str, locale: str = "vi") -> IntentResult:
    """Classify a user reply into confirmed/rejected/unclear.

    Locale defaults to vi (per frontend/AGENTS.md vi-primary).
    """
    if not text:
        return IntentResult(IntentLabel.UNCLEAR, 0.0)

    norm = _normalize(text)
    phrases = _PHRASES.get(locale, _PHRASES["en"])

    for phrase in phrases[IntentLabel.CONFIRMED]:
        if phrase in norm:
            return IntentResult(IntentLabel.CONFIRMED, 1.0, phrase)
    for phrase in phrases[IntentLabel.REJECTED]:
        if phrase in norm:
            return IntentResult(IntentLabel.REJECTED, 1.0, phrase)

    return IntentResult(IntentLabel.UNCLEAR, 0.0)
```

### T7.3 — Replace inline detection in `loop.py`

Replace `_detect_reply_signal` (loop.py:332-350) and `_contains_any` (loop.py:353-371) with:

```python
from app.agent.intent.classifier import classify, IntentLabel

def _detect_reply_signal(messages, locale: str = "vi"):
    for message in reversed(messages):
        if message.role != "user":
            continue
        result = classify(str(message.content), locale=locale)
        if result.label == IntentLabel.CONFIRMED:
            return "confirmed"
        if result.label == IntentLabel.REJECTED:
            return "rejected"
        return "unclear"
    return None
```

Update call sites to pass locale from session state.

### T7.4 — Add tests for IntentClassifier

`agents/tests/agent/intent/test_classifier.py`:

```python
import pytest
from app.agent.intent.classifier import classify, IntentLabel


@pytest.mark.parametrize("text", ["đồng ý", "ĐỒNG Ý", "vâng", "ok", "ừ"])
def test_vi_confirmed(text):
    assert classify(text, locale="vi").label == IntentLabel.CONFIRMED


@pytest.mark.parametrize("text", ["không", "hủy", "thôi"])
def test_vi_rejected(text):
    assert classify(text, locale="vi").label == IntentLabel.REJECTED


@pytest.mark.parametrize("text", ["yes", "ok", "sure"])
def test_en_confirmed(text):
    assert classify(text, locale="en").label == IntentLabel.CONFIRMED


def test_unclear():
    assert classify("hmm what?", locale="vi").label == IntentLabel.UNCLEAR
```

### T7.5 — Resolve `auth.py` vs `auth_context.py` duplication

```bash
# Find all importers
grep -rln "from app.auth\b\|from app.auth_context\|import app.auth\b\|import app.auth_context" agents/
```

Decide canonical module based on imports. Move remaining functions to canonical, delete other. Update imports.

### T7.6 — Wire `telegram_bot/manual_commands.py`

If Phase 0 found `manual_commands` not registered:

`agents/app/telegram_bot/bot.py`:

```python
from app.telegram_bot.manual_commands import (
    balance_command, debt_command, settle_command,
)

# In Application builder:
app.add_handler(CommandHandler("balance", balance_command))
app.add_handler(CommandHandler("debt", debt_command))
app.add_handler(CommandHandler("settle", settle_command))
```

If registered: skip.

### T7.7 — Document provider registry

`agents/app/agent/providers/README.md`:

```markdown
# LLM Providers

CourtPay supports 5 providers via the registry. Most users need only one.

| Provider | Use case |
|---|---|
| anthropic | Default Claude. Recommended. |
| openai | GPT-4o for vision tasks (receipts). |
| gemini | Backup / fallback. |
| openrouter | Multi-model routing. |
| zai | Z.ai / GLM models. |

Add a provider: implement `LLMProvider` interface in `providers/your.py`,
register in `registry.py`.

Selection: `AGENT_PROVIDER` env var. Default = `anthropic`.
```

### T7.8 — Add `/balance`, `/debt`, `/settle` Telegram tests

`agents/tests/telegram_bot/test_manual_commands.py`: smoke tests for each command with a mocked DB session.

---

## Verification

- [ ] `uv run pytest agents/tests/agent/intent/test_classifier.py` passes
- [ ] `uv run pytest` (full agents suite) passes
- [ ] `ruff check agents/` passes
- [ ] Manual: register Telegram bot, send `/balance` → response within 5s
- [ ] Manual: send `/debt @linh` (admin only) → response lists debt pairs
- [ ] `grep -rn "đồng ý\|dong y" agents/app/agent/execution/` returns 0 hits
- [ ] G4 partial: `/balance` roundtrip works

## Done when

Confirm detection is locale-aware and tested. Auth dedup done. Manual_commands live. Provider count documented.

Phase 8 (local cache) and beyond switch back to frontend.
