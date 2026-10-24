"""Probe: does the model route to the right skill, and does the prompt
size change the answer?

Sends the same question to the configured model three times — with a
minimal instruction, with the production orchestrator prompt, and with
the orchestrator prompt plus the skills block — and prints which module
each one picks, with the time and token cost of each call.

Run inside the agents container:

    docker compose exec agents uv run python scripts/probe_skill_routing.py
"""

import asyncio
import os
import time

import litellm

from courtpay_agents.agent.prompts import SYSTEM_PROMPT
from courtpay_agents.config import settings

QUESTION = "Liệt kê các thành viên trong nhóm."

SKILLS_BLOCK = """
<skills_system>
## Available Skills
<skill><name>module-debt</name><description>Khám phá nợ, settle batch, QR đơn, xác nhận, partial, payment review. Use khi user nói nợ, trả, QR, tất toán, xác nhận, duyệt, chuyển khoản.</description></skill>
<skill><name>module-event</name><description>Lịch đánh cầu lông — list / vote / close voting / convert thành expense / cancel. Use khi user nói event, lịch đánh, vote, sửa giờ.</description></skill>
<skill><name>module-expense</name><description>Tạo expense 1 dòng / multi-line / ảnh. close / cancel / delete / reopen / list / update. Use khi user nói tạo expense, đặt sân, bill, ảnh hóa đơn, ghi chi, đóng expense.</description></skill>
<skill><name>module-member</name><description>CRUD thành viên + xem số dư. RBAC: add/update/remove chỉ admin/owner. Use khi user nói list members, thêm member, số dư, ai trong nhóm, đổi tên.</description></skill>
<skill><name>module-recurring</name><description>Template chi phí định kỳ (weekly, custom) + execute + pause/resume. Use khi user nói đặt lịch, mỗi tuần, recurring, chạy recurring, tạm dừng, tiếp tục.</description></skill>
<skill><name>module-reporting</name><description>Tổng kết, báo cáo tháng, lịch sử expense, tổng nợ, số dư. Read-only. Use khi user nói tổng kết, báo cáo, summary, monthly.</description></skill>
</skills_system>
"""

MINIMAL = (
    "Bạn phân loại ý định của user vào đúng 1 module. "
    "Chỉ trả lời tên module, không giải thích.\n"
    "Các module: module-member, module-debt, module-expense, module-event, "
    "module-recurring, module-reporting.\n"
    f"User: {QUESTION}"
)


async def ask(system: str, user: str) -> tuple[str, float, int]:
    started = time.perf_counter()
    response = await litellm.acompletion(
        model=settings.LLM_MODEL,
        api_key=settings.AZURE_OPENAI_API_KEY,
        api_base=settings.AZURE_OPENAI_ENDPOINT,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        timeout=60,
    )
    elapsed = time.perf_counter() - started
    usage = response.usage
    return (
        response.choices[0].message.content or "",
        elapsed,
        getattr(usage, "completion_tokens", 0),
    )


async def main() -> None:
    os.environ["AZURE_API_VERSION"] = (
        settings.AZURE_OPENAI_API_VERSION or "2024-12-01-preview"
    )

    for label, system, user in [
        ("minimal", "Bạn là trợ lý CourtPay.", MINIMAL),
        ("orchestrator prompt", SYSTEM_PROMPT, QUESTION),
        ("orchestrator + skills block", SYSTEM_PROMPT + SKILLS_BLOCK, QUESTION),
    ]:
        try:
            text, elapsed, tokens = await ask(system, user)
            print(f"\n--- {label}: {elapsed:.2f}s, {tokens} output tokens")
            print(text[:400])
        except Exception as exc:  # noqa: BLE001
            print(f"\n--- {label}: FAILED {exc}")


if __name__ == "__main__":
    asyncio.run(main())
