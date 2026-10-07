# Phase 04 — Image attachment in chat run

## Outcome

`image_bill` scenario (single-turn with PNG attachment) calls `create_expense` after the LLM parses the receipt.

## Root cause

Scenario 05_image_bill.json has:
```json
{
  "user_msg": "Tạo expense từ ảnh hóa đơn này giúp tôi.",
  "images": ["scripts/test_receipt.png"],
  "must_call": ["create_expense"]
}
```

`simulate_user_cases.py:212` builds `messages = [Message(role="user", content=turn.user_msg)]` — only the text. The `images` field is dropped. LLM never sees the receipt → falls back to text → asks for amount → exits turn empty.

## Files to modify

- `agents/scripts/simulate_user_cases.py` — read `turn.images`, load each path, attach as base64 to `Message` (or whatever Agno's image field is).
- Verify Agno `Message` supports `images` list. If not, base64-encode into `content` as markdown image.

## Implementation

In `simulate_user_cases.py:212`:

```python
from agno.models.message import Message
from pathlib import Path
import base64, mimetypes

# build user message with optional image attachments
content = turn.user_msg
images = getattr(turn, "images", None) or []
attachments: list[dict] = []
for img_path in images:
    p = Path(img_path)
    if not p.exists():
        continue
    mime, _ = mimetypes.guess_type(str(p))
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    attachments.append({
        "mime_type": mime or "image/png",
        "data": b64,
        "filename": p.name,
    })
messages = [Message(role="user", content=content, images=attachments or None)]
```

If Agno Message has no `images` kwarg, fall back to data URL:
```python
if attachments:
    content = content + "\n\n" + "\n".join(
        f"data:image/png;base64,{a['data']}" for a in attachments
    )
```

## Verify

- Run smoke `--filter image_bill` → pass. Agent calls `create_expense` with parsed amount.
- If Agno Message doesn't accept images kwarg, run a tiny standalone test:
  ```python
  from agno.models.message import Message
  m = Message(role="user", content="test", images=[{"mime_type":"image/png","data":"..."}])
  ```

## Risks

- Agno may not render `images` kwarg for LiteLLM provider (azure/gpt-6-luna). May need OpenAI-style content array.
- Image size: 1MB base64 fits in token budget. Larger images may OOM.

## Rollback

Revert `simulate_user_cases.py`. The `images` field is read-only on the scenario side, so scenarios stay compatible.
