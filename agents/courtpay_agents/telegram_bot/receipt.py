"""The bill text a photo leaves behind.

A photo reaches exactly one turn: the session stores the message *text*, so a
later turn sees only ``[Ảnh đính kèm: 1 ảnh]``. The user asks "hóa đơn gồm
những gì?" on the next turn and the model has nothing to read — it apologises,
or worse, invents amounts.

One cheap vision pass turns the picture into the lines it contains. That text
is saved with the user message, so every later turn — items, payer, split —
reads the same bill without the bytes and without another download.
"""

import logging
import uuid

from agno.media import Image
from agno.models.message import Message

from courtpay_agents.agent.llm.container import build_llm_config_service
from courtpay_agents.agent.llm.domain import MissingLLMKeyError, UserLLMConfig
from courtpay_agents.agent.llm.model_factory import LiteLLMModelFactory

logger = logging.getLogger("courtpay_agents.telegram_bot.receipt")

RECEIPT_DIGEST_PROMPT = """Đọc hoá đơn trong ảnh và trả về ĐÚNG một khối JSON, không giải thích:
{"merchant": str|null, "line_items": [{"name": str, "qty": number|null, "amount": number}],
 "subtotal": number|null, "discount": number|null, "total": number|null}

Quy tắc:
- amount/subtotal/discount/total là số nguyên VND, không dấu chấm, không đơn vị.
- amount là tổng tiền của cả dòng như in trên hoá đơn (đã nhân số lượng), không phải đơn giá.
- Mỗi dòng món trên hoá đơn là một phần tử line_items, giữ nguyên tên món như in.
- Chỉ trả JSON thuần, không bọc trong ```.
- Nếu ảnh không phải hoá đơn, trả {"merchant": null, "line_items": [], "subtotal": null, "discount": null, "total": null}."""


async def resolve_receipt_model(db, user_id: uuid.UUID) -> UserLLMConfig | None:
    """The user's model configuration, or None when no key is stored.

    Call this in a short transaction: the vision call below must not hold a
    database connection while it waits on the provider.
    """
    try:
        return await build_llm_config_service(db).resolve(user_id)
    except MissingLLMKeyError:
        return None


async def extract_receipt_digest(
    config: UserLLMConfig, user_id: uuid.UUID, images: list[Image]
) -> str | None:
    """The bill as text (merchant, every line, totals), or None.

    Best effort: an unreadable photo or a provider hiccup returns None and the
    turn proceeds with the image itself, which is still the primary input.
    """
    model = LiteLLMModelFactory().build(config)
    try:
        response = await model.aresponse(
            messages=[Message(role="user", content=RECEIPT_DIGEST_PROMPT, images=list(images))],
        )
    except Exception as e:
        logger.warning("Receipt digest failed for user %s: %s", user_id, e)
        return None

    content = (getattr(response, "content", None) or "").strip()
    return content or None
