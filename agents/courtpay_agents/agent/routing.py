"""Intent routing in code.

The agent used to pick a module itself: the model chose a skill name and
called ``get_skill_instructions`` to load it. That cost a second LLM round
trip on every turn, and the model picked the wrong module often enough
that the assistant answered "I could not retrieve the member list" for a
plain "list the members" question.

Routing happens here instead, in code:

1. The user message is matched against a keyword table per module.
2. The winning module decides which tools are exposed for this turn and
   which operating rules are injected into the system prompt.
3. When nothing matches, the read-only tools of every module stay
   available, so the assistant can still answer a factual question
   instead of claiming it cannot reach the data.

The tool list of each module comes from the ``allowed-tools`` frontmatter
of its skill file, so the skill files stay the single source of truth.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

SKILLS_DIR = Path(__file__).parent / "skills"

# Read-only tools. Used when the router cannot place the message: the
# assistant may look things up, but it may not mutate anything.
READ_ONLY_TOOLS: tuple[str, ...] = (
    "list_members",
    "get_balance",
    "get_debts",
    "get_debt_pairs",
    "get_debt_summary",
    "get_simplified_debts",
    "list_expenses",
    "get_expense_detail",
    "get_summary",
    "get_monthly_report",
    "list_events",
    "list_recurring",
    "list_settlements",
    "list_transfers",
    "list_notes",
    "list_notifications",
    "get_activity_log",
)

# Keyword table. Longer, more specific phrases score higher, so
# "công nợ" beats a bare "nợ" and "thành viên" beats a bare "thêm".
MODULE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "module-expense": (
        "tạo expense",
        "ghi chi",
        "ghi chí",
        "đặt sân",
        "đặt sân",
        "hóa đơn",
        "hoa don",
        "bill",
        "split",
        "chia đôi",
        "đóng expense",
        "hủy expense",
        "sửa expense",
        "mở lại expense",
        "reopen",
        "expense",
        "receipt",
        "ảnh hoá đơn",
        "khoản chi",
        "khoan chi",
        "chi tiết chi",
        "danh sách chi",
        "booking",
        "cầu sân",
        "cau san",
        "thuê sân",
        "thue san",
    ),
    "module-debt": (
        "công nợ",
        "tất toán",
        "tat toan",
        "chuyển khoản",
        "chuyen khoan",
        "trả nợ",
        "tra no",
        "transfer",
        "trả tiền",
        "xác nhận",
        "xac nhan",
        "duyệt",
        "duyet",
        "nợ",
        "no ",
        "settle",
        "qr",
        "đã chuyển rồi",
        "da chuyen roi",
        "gửi rồi",
        "gui roi",
        "gửi tiền rồi",
        "gui tien roi",
        "đã gửi tiền",
        "da gui tien",
        "chuyển khoản rồi",
        "chuyen khoan roi",
    ),
    "module-member": (
        "thành viên",
        "thanh vien",
        "số dư",
        "so du",
        "balance",
        "ai trong nhóm",
        "ai trong nhom",
        "thêm thành viên",
        "vào nhóm",
        "vao nhom",
        "thêm người",
        "add member",
        "thêm vào",
        "đổi tên",
        "doi ten",
        "xoá thành viên",
        "xóa thành viên",
        "member",
    ),
    "module-event": (
        "lịch đánh",
        "lich danh",
        "bình chọn",
        "binh chon",
        "sự kiện",
        "su kien",
        "đóng vote",
        "vote",
        "event",
    ),
    "module-recurring": (
        "recurring",
        "đặt lịch",
        "dat lich",
        "mỗi tuần",
        "moi tuan",
        "hàng tuần",
        "hang tuan",
        "lặp lại",
        "lap lai",
        "tạm dừng",
        "tam dung",
    ),
    "module-reporting": (
        "tổng kết",
        "tong ket",
        "tổng quan",
        "tong quan",
        "tổng chi",
        "báo cáo",
        "bao cao",
        "thống kê",
        "thong ke",
        "summary",
        "monthly",
    ),
}

# Module order used to break a score tie. Reads win over mutations: a
# question that could be either is answered from data, not from a write.
MODULE_PRIORITY: tuple[str, ...] = (
    "module-reporting",
    "module-member",
    "module-debt",
    "module-expense",
    "module-event",
    "module-recurring",
)


# A short reply that continues the previous turn ("ok", "ok thêm đi",
# "ok xác nhận batch đó"). It carries no keyword of its own, so the
# router keeps the module of the previous turn.
CONTINUATION_PATTERN = re.compile(
    r"^(ok|okay|okey|u|uh|yes|yep|dong y|vang|duoc|lam di|tai)\b.*"
)


def is_continuation(message: str) -> bool:
    """True when the message is a short confirmation of the last turn.

    Short and affirmative: "ok thêm đi", "ok xác nhận batch đó". A longer
    message that starts with "ok" but adds a new question is a new
    request, not a confirmation.
    """
    text = normalize(message)
    if not text or len(text) > 40 or len(text.split()) > 6:
        return False
    return bool(CONTINUATION_PATTERN.match(text))


# Words that mean "look something up" rather than "do something". A
# message with one of them continues the conversation as a question, so
# it gets the read-only tools instead of the write tools of the module
# it happens to follow.
LOOKUP_WORDS: tuple[str, ...] = (
    "xem",
    "liet ke",
    "list",
    "show",
    "co bao nhieu",
    "so du",
    "kiem tra",
    "tra cuu",
    "bao cao",
    "tong ket",
    "tong quan",
    "lich su",
)


def is_lookup(message: str) -> bool:
    """True when the message asks to see something, not to change it."""
    text = normalize(message)
    return any(word in text for word in LOOKUP_WORDS)


def is_detail_followup(message: str) -> bool:
    """True when a message carries details but no topic of its own.

    "cầu chia 4 đều, nước chia 4 đều" is the second turn of a bill: it
    holds numbers (amounts, split counts, times) but no keyword, so the
    router cannot place it. Keeping the module of the turn it belongs to
    is what keeps the write tools available.
    """
    text = normalize(message)
    if not text or len(text) > 240:
        return False
    return any(ch.isdigit() for ch in text)


@dataclass(frozen=True)
class Route:
    """The routing decision for one user message."""

    module: str | None
    tools: tuple[str, ...]
    rules: str
    confidence: str  # "high" | "image" | "continued" | "low" | "none"

    @property
    def is_discovery(self) -> bool:
        """True when no module matched and the read-only tools are exposed."""
        return self.module is None


def normalize(text: str) -> str:
    """Lowercase, strip diacritics, collapse whitespace.

    Vietnamese users type with and without diacritics, so both have to
    match the same keyword.
    """
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    # "đ" has no decomposition, so it is mapped by hand.
    stripped = stripped.replace("đ", "d").replace("Đ", "D")
    return re.sub(r"\s+", " ", stripped.lower()).strip()


@lru_cache(maxsize=1)
def module_tools() -> dict[str, tuple[str, ...]]:
    """The allowed tools of each module, read from the skill frontmatter."""
    from agno.skills import LocalSkills, Skills

    skills = Skills(loaders=[LocalSkills(str(SKILLS_DIR))])
    result: dict[str, tuple[str, ...]] = {}
    for skill in skills.get_all_skills() or []:
        if not skill.name.startswith("module-"):
            continue
        result[skill.name] = tuple(skill.allowed_tools or ())
    return result


@lru_cache(maxsize=1)
def module_rules() -> dict[str, str]:
    """The operating rules of each module (the skill body)."""
    from agno.skills import LocalSkills, Skills

    skills = Skills(loaders=[LocalSkills(str(SKILLS_DIR))])
    result: dict[str, str] = {}
    for skill in skills.get_all_skills() or []:
        if not skill.name.startswith("module-"):
            continue
        result[skill.name] = (skill.instructions or "").strip()
    return result


def _keyword_match(text: str, keyword: str) -> tuple[int, int] | None:
    """(length, position) of a keyword in the text, or None when it misses."""
    normalized = normalize(keyword)
    if not normalized:
        return None
    # Whole-word match. Vietnamese keywords normalize to short syllables —
    # "nợ" becomes "no" — and a raw substring search made "nội dung" ("noi
    # dung") read as a debt message, so a caption-less photo routed to the
    # debt tools and could never be recorded as an expense.
    match = re.search(rf"(?<![0-9a-z]){re.escape(normalized)}(?![0-9a-z])", text)
    if match is None:
        return None
    return len(normalized), match.start()


def _score_keywords(text: str, keywords: tuple[str, ...]) -> tuple[int, int]:
    """Score one module's keywords against the text.

    Returns (score, first_position) where score is the sum of the matched
    keyword lengths and first_position is the position of the first match
    (-1 when nothing matched).
    """
    score = 0
    first = -1
    for keyword in keywords:
        match = _keyword_match(text, keyword)
        if match is None:
            continue
        length, position = match
        score += length
        if first < 0 or position < first:
            first = position
    return score, first


def score_modules(message: str) -> dict[str, tuple[int, int]]:
    """Score every module against the message.

    A keyword match scores its own length, so a specific phrase
    ("công nợ") outweighs a loose one ("nợ"). The second number is the
    position of the first match, used to break a tie: in "chuyển event
    thành expense" the event comes first, and that is the module the
    user is talking about.
    """
    text = normalize(message)
    scores: dict[str, tuple[int, int]] = {}
    for module, keywords in MODULE_KEYWORDS.items():
        score, first = _score_keywords(text, keywords)
        if score:
            scores[module] = (score, first)
    return scores


def route_message(message: str, *, has_images: bool = False) -> Route:
    """Route one user message to a module.

    - A clear winner exposes that module's tools and rules.
    - A tie between modules exposes the read-only tools of every module:
      the assistant can look the answer up instead of guessing.
    - No match at all does the same, and the prompt tells the assistant to
      ask one short clarifying question when the request is a write.
    - An attached image with no module of its own is a bill: route to the
      expense module so the assistant can read the receipt and record it.
      A keyword still wins, so "ảnh QR chuyển khoản" keeps the debt module.
    """
    scores = score_modules(message)
    tools_by_module = module_tools()
    rules_by_module = module_rules()

    if scores:
        # The module whose keyword appears first in the message is the
        # one the user is talking about ("chuyển event thành expense" is
        # an event action); the keyword length breaks a tie.
        best = min(
            scores.items(),
            key=lambda item: (item[1][1], -item[1][0]),
        )[0]
        winners = [best]
        if len(winners) == 1:
            module = winners[0]
            return Route(
                module=module,
                tools=tools_by_module.get(module, ()),
                rules=rules_by_module.get(module, ""),
                confidence="high",
            )

    if has_images:
        # A picture in this chat is a receipt the user wants recorded. The
        # keyword table already had "ảnh hoá đơn", but an attached image with
        # no caption carried no text to match, so the turn fell back to the
        # read-only tools and the assistant answered "I only look things up".
        module = "module-expense"
        return Route(
            module=module,
            tools=tools_by_module.get(module, ()),
            rules=rules_by_module.get(module, ""),
            confidence="image",
        )

    return Route(
        module=None,
        tools=READ_ONLY_TOOLS,
        rules="",
        confidence="none" if not scores else "low",
    )


# The module a chat last acted in, keyed by agent session (one per member and
# channel). A follow-up ("ok tạo đi", "tổng là 630.000đ, chia đều cho Alice và
# Bob") carries no keyword of its own, so the router cannot place it; without
# this memory the turn falls back to the read-only tools and the write the user
# just confirmed cannot happen.
_LAST_MODULE_BY_SESSION: dict[str, str] = {}


def continued_route(session_key: str) -> Route | None:
    """The route that continues the session's previous module."""
    module = _LAST_MODULE_BY_SESSION.get(session_key, "")
    if not module:
        return None
    return Route(
        module=module,
        tools=module_tools().get(module, ()),
        rules=module_rules().get(module, ""),
        confidence="continued",
    )


def remember_route_module(session_key: str, route: Route) -> None:
    """Remember the module of this turn for the next one.

    The module is remembered even when it is "no module", so a confirmation
    never inherits the module of an older turn.
    """
    _LAST_MODULE_BY_SESSION[session_key] = route.module or ""


def route_for_session(session_key: str, message: str, *, has_images: bool = False) -> Route:
    """Route a message in the context of its session.

    A message the router cannot place continues the conversation: keep the
    module of the turn it belongs to, so a follow-up keeps that module's write
    tools. A lookup is not a continuation - "danh sách thành viên?" after a
    bill is a question, not a request to write.
    """
    route = route_message(message, has_images=has_images)
    if route.module is None and not is_lookup(message):
        route = continued_route(session_key) or route
    remember_route_module(session_key, route)
    return route
