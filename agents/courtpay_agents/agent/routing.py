"""Intent routing in code.

The agent used to pick a module itself: the model chose a skill name and
called ``get_skill_instructions`` to load it. That cost a second LLM round
trip on every turn, and the model picked the wrong module often enough
that the assistant answered "I could not retrieve the member list" for a
plain "list the members" question.

Routing happens here instead, in code:

1. The user message is matched against a keyword table per module.
2. The winning module keeps its tools and rules; the rest of the turn's
   tool list is a search result: every tool's hints (its module's keywords
   plus the words of its name) are scored against the message, and the
   best-scoring read-only tools fill the list up to MAX_TURN_TOOLS. A
   question naming four topics therefore gets all four, not the first
   three modules the keyword table happened to rank.
3. When nothing matches, the read-only tools of every module stay
   available, so the assistant can still answer a factual question
   instead of claiming it cannot reach the data.

The tool list of each module comes from the ``allowed-tools`` frontmatter
of its skill file, so the skill files stay the single source of truth.
"""

from __future__ import annotations

import os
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
    "get_my_debts_by_creditor",
    "get_open_transfers_by_status",
    "get_pairwise_debts",
    "list_expenses",
    "get_expense_detail",
    "validate_cash_out",
    "get_summary",
    "get_monthly_report",
    "list_events",
    "list_recurring",
    "list_settlements",
    "list_transfers",
    "generate_bank_transfer_qr",
    "list_notes",
    "list_notifications",
    "get_activity_log",
)

# Ceiling on the tools exposed in one turn. The routed module keeps every
# tool it owns (writes included); the remaining budget is search results.
# Above this the schemas cost more tokens than they save in wrong calls.
MAX_TURN_TOOLS = 20

# Words that appear in nearly every tool docstring and describe the reply
# shape, not the job. Kept out of the hints so "returns a dict" cannot make
# every tool match every question.
_DESCRIPTION_STOPWORDS = frozenset(
    {
        "a", "an", "the", "and", "or", "of", "to", "in",
        "on", "for", "with", "from", "by", "is", "are", "was",
        "were", "be", "been", "being", "this", "that", "these", "those",
        "it", "its", "as", "at", "not", "no", "if", "then",
        "than", "so", "such", "can", "may", "will", "shall", "must",
        "should", "has", "have", "had", "do", "does", "did", "return",
        "returns", "returned", "result", "results", "data", "args", "arg", "argument",
        "arguments", "parameter", "parameters", "field", "fields", "value", "values", "example",
        "examples", "success", "message", "error", "errors", "string", "str", "dict",
        "list", "boolean", "integer", "optional", "required", "default", "note", "notes",
        "see", "e", "g", "i", "ie", "eg", "cua", "va",
        "cho", "voi", "mot", "cac", "nhung", "khi", "thi", "la",
        "co", "duoc", "trong", "de", "ra", "vao", "tu",
        "den", "ve", "nay", "hoac", "neu", "khong", "toi",
        "ban", "minh", "gi", "nao", "bao", "nhieu", "hay", "roi",
        "da", "dang", "se", "cung", "nhu", "tung", "moi",
    }
)


# Tool-name words that carry no intent; they only pad the search hints.
_TOOL_NAME_STOPWORDS = frozenset(
    {
        "get", "list", "create", "update", "delete", "cancel", "reopen",
        "close", "set", "add", "by", "for", "the", "and", "to", "of",
        "my", "all", "status", "detail", "details",
    }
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
        "xác nhận batch",
        "xác nhận settlement",
        "huỷ batch",
        "hủy batch",
        "cancel settlement",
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
        "định kỳ",
        "dinh ky",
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


# A reply that only confirms the pending preview ("xác nhận", "ok xác nhận",
# "đồng ý", "đúng rồi"). It must keep the module of the preview it answers
# instead of letting any confirmation word pull the turn to another module.
# An explicit "xác nhận batch" / "xác nhận settlement" keeps its debt route.
_CONFIRM_TOKEN = (
    r"(?:ok|okay|okey|oke|okie|u|uh|yes|yep|vang|duoc|dc|dong y|dung roi|dung|"
    r"chinh xac|xac nhan|chap nhan|lam di|tiep tuc|chac chan)"
)
_CONFIRM_SUBJECT = r"(?:(?:toi|minh|em|anh|chi|tui)\s+)?"
# A bare "có" is the shortest Vietnamese yes. It is allowed only as the whole
# reply (plus fillers), never as a prefix, so "tôi có câu hỏi khác" is not
# mistaken for a confirmation.
_SHORT_AFFIRMATION = r"(?:co|uh)"
_BARE_CONFIRMATION_PATTERN = re.compile(
    rf"^{_CONFIRM_SUBJECT}(?:{_CONFIRM_TOKEN}|{_SHORT_AFFIRMATION})"
    rf"(?:\s+(?:{_CONFIRM_TOKEN}|{_SHORT_AFFIRMATION}|nhe|nha|luon|roi|vay|do|day|chu|a|ha|nhi))*$"
)
_CONFIRM_START_PATTERN = re.compile(
    rf"^{_CONFIRM_SUBJECT}{_CONFIRM_TOKEN}(?:\s|$)"
)
_CONFIRM_EXACT_PATTERN = re.compile(
    r"^(?:(?:toi|minh|em|anh|chi|tui)\s+)?(?:"
    r"xong(?:\s+(?:roi|nhe|nha|di|luon|vay|do))*"
    r"|(?:da\s+)?(?:chuyen|gui)(?:\s+(?:roi|nhe|nha|luon|vay|do))*"
    r"|(?:tao|them|dong|chay|xoa|duyet|gui)(?:\s+(?:di|luon|roi|nhe|nha|ngay)){1,2}"
    r")$"
)
_REJECTION_PATTERN = re.compile(
    r"(^|\s)(khong|huy|cancel|stop|khoi|thoi|tu choi|chua)(\s|$)"
    r"|(^|\s)dung lai(\s|$)"
)
# Accented negatives must be caught before normalize() strips diacritics:
# "đừng" folds to "dung", which is also the affirmative token "đúng".
_RAW_NEGATIVE_PATTERN = re.compile(
    r"(?:^|[\s,.;:!?])(đừng|dừng|không|chưa|hủy|huỷ|từ\s+chối|chưa\s+nhận)"
    r"(?=$|[\s,.;:!?])",
    re.IGNORECASE,
)
# A draft-preview question whose draft values may stay in a tool-less reply.
# The confirmation form requires "không?" at the end; the action question
# carries a write verb right after "Bạn (muốn) ...?" (for example
# "Bạn muốn thêm Eve với SĐT 0901112222?"). Neither may cross a sentence or
# question boundary.
_DRAFT_PREVIEW_PATTERN = re.compile(
    r"\bban\s+(?:"
    r"xac\s+nhan(?:(?![?!]|\.(?=\s|$))[^\n]){1,300}khong"
    r"|(?:(?:co\s+)?muon\s+)?"
    r"(?:them|tao|sua|cap\s+nhat|xoa|xo|dong|huy|duyet|tu\s+choi|"
    r"mo\s+lai|chay|tam\s+dung|tiep\s+tuc|thanh\s+toan|settle|ghi\s+nhan)"
    r"(?:(?![?!]|\.(?=\s|$))[^\n]){0,300}"
    r")\?\s*$"
)
# Verbs that ask for a mutation. A question carrying one of them ("tạo bill
# ... được không?") must keep the module's write tools exposed so the
# confirmation preview can lead to the write on the next turn.
WRITE_INTENT_PATTERN = re.compile(
    r"(^|\s)(tao|them|xoa|sua|cap nhat|doi ten|doi role|doi payer|chot|"
    r"mo lai|huy|duyet|tu choi|xac nhan|gui|tam dung|bat lai|khoi phuc|"
    r"vote|bo phieu|dang ky|tra no|thanh toan|settle|tao lai)(\s|$)"
)


def is_bare_confirmation(message: str) -> bool:
    """True for a short reply that only confirms the previous preview.

    Explicit debt references ("xác nhận batch", "xác nhận chuyển khoản")
    are not bare: they keep their own module route.
    """
    text = normalize(message)
    if not text or len(text) > 40 or len(text.split()) > 6:
        return False
    if any(
        marker in text
        for marker in ("batch", "settlement", "settle", "transfer", "chuyen khoan", "qr")
    ):
        return False
    return bool(_BARE_CONFIRMATION_PATTERN.match(text))


def is_write_confirmation(message: str) -> bool:
    """True when the user affirmatively confirmed the previous draft.

    Used by the code-level write gate: a write tool is refused unless the
    current user message is a confirmation (or is a clear action from a
    direct request in tests/legacy flows without the gate attribute).
    """
    raw = message
    text = normalize(raw)
    if not text or len(text) > 80 or len(text.split()) > 12:
        return False
    if "?" in raw:
        return False
    if _RAW_NEGATIVE_PATTERN.search(raw):
        return False
    clean = re.sub(r"[,.;:!]+", " ", text).strip()
    if _REJECTION_PATTERN.search(clean):
        return False
    if is_lookup(raw):
        return False
    if _BARE_CONFIRMATION_PATTERN.match(clean):
        return True
    if _CONFIRM_EXACT_PATTERN.match(clean):
        return True
    return bool(_CONFIRM_START_PATTERN.match(clean))


def is_write_preview(content: str | None) -> bool:
    """True when an assistant reply ends by asking to confirm a write draft."""
    return bool(content and _DRAFT_PREVIEW_PATTERN.search(normalize(content)))


def has_write_intent(message: str) -> bool:
    """True when the message asks to change something, even as a question."""
    text = normalize(message)
    if not text or is_lookup(message):
        return False
    return WRITE_INTENT_PATTERN.search(text) is not None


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


# Read-only tools that belong to no module: without an explicit mention the
# module route cannot expose them, so "thông báo mới?" was unanswerable.
CROSS_CUT_READ_TOOLS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("list_notifications", ("thong bao", "notification", "nhac nho")),
    ("get_activity_log", ("hoat dong", "activity", "lich su", "audit")),
    ("list_notes", ("ghi chu", "note", "notes")),
)

# A question that names several modules must be answered in full; the
# narrow route used to answer only the part whose module won.
MULTI_TOPIC_RULE = """## Nhiều chủ đề trong một câu hỏi
- Câu hỏi nêu nhiều chủ đề: gọi tool của TỪNG module liên quan TRƯỚC khi trả lời.
- Trả lời đủ từng phần theo đúng thứ tự đã hỏi; KHÔNG bỏ phần nào, KHÔNG gộp số liệu khác nghĩa.
- Nếu một phần không tra được, nói rõ phần đó thiếu gì; không thay bằng phỏng đoán."""

_QUESTION_PATTERN = re.compile(
    r"(^|\s)(ai|gi|nao|bao nhieu|may|the nao|khi nao|khong)(\s|$)"
)


def is_question(message: str) -> bool:
    """True when the message asks for information rather than action.

    A question may name several modules ("sự kiện sắp tới và ai đang nợ?").
    The router uses this to expose the read-only tools of every module the
    message names, while a request to change something keeps the narrow
    single-module route. Lookup words count, so does a question mark or an
    interrogative word.
    """
    if not message:
        return False
    if "?" in message or is_lookup(message):
        return True
    return _QUESTION_PATTERN.search(normalize(message)) is not None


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
    confidence: str  # "high" | "multi" | "image" | "continued" | "none"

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

    Returns ``(score, first_position)``: ``score`` sums the matched keyword
    lengths, ``first_position`` is where the earliest match starts.

    The two numbers are used in opposite orders by the two callers. The
    primary module is the one whose keyword comes *first* in the message
    ("chuyển event thành expense" is an event action; length only breaks a
    tie). The extra modules are the ones with the *longest* total match, so
    a specific phrase ("công nợ") outranks a loose one ("nợ").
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
    text = normalize(message)

    if scores:
        # The module whose keyword appears first in the message is the
        # one the user is talking about ("chuyển event thành expense" is
        # an event action); the keyword length breaks a tie.
        best = min(
            scores.items(),
            key=lambda item: (
                item[1][1],
                -item[1][0],
                MODULE_PRIORITY.index(item[0])
                if item[0] in MODULE_PRIORITY
                else len(MODULE_PRIORITY),
            ),
        )[0]
        return _module_route(
            best,
            tools_by_module,
            rules_by_module,
            text,
            widen=is_question(message) and not has_write_intent(message),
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

    # Discovery already exposes the whole read-only catalogue, so a named
    # cross-cut tool adds nothing here: keep the stable full tuple. This is
    # the only way to arrive with no module, so the confidence is always
    # "none" - the "low" value of the old ternary was unreachable.
    return Route(
        module=None,
        tools=READ_ONLY_TOOLS,
        rules="",
        confidence="none",
    )


def _mentioned_read_tools(text: str) -> tuple[str, ...]:
    """Cross-cut read tools the message names by keyword."""
    return tuple(
        tool
        for tool, keywords in CROSS_CUT_READ_TOOLS
        if any(keyword in text for keyword in keywords)
    )


@lru_cache(maxsize=1)
def tool_index() -> dict[str, tuple[str, tuple[str, ...]]]:
    """Every tool with its owning module and the words that ask for it.

    The index is the router's search space. Hints are the owning module's
    keywords plus the meaningful words of the tool name, so
    ``get_open_transfers_by_status`` answers to "transfer"/"chuyen khoan"
    without a second hand-written table.
    """
    index: dict[str, tuple[str, tuple[str, ...]]] = {}
    for module, tools in module_tools().items():
        module_hints = tuple(
            dict.fromkeys(
                normalize(keyword) for keyword in MODULE_KEYWORDS.get(module, ())
            )
        )
        for tool in tools:
            words = tuple(
                word
                for word in tool.split("_")
                if word and word not in _TOOL_NAME_STOPWORDS
            )
            # A read tool can be listed by several modules (pairwise debts
            # belong to debt and reporting). Keep the first owner and union
            # the hints, otherwise the later module hides the earlier
            # module's keywords and a plain "nợ" cannot find the tool.
            owner, hints = index.get(tool, (module, ()))
            index[tool] = (owner, hints + tuple(h for h in module_hints + words if h not in hints))
    for tool, keywords in CROSS_CUT_READ_TOOLS:
        module, hints = index.get(tool, ("", ()))
        index[tool] = (module, hints + tuple(normalize(k) for k in keywords))
    for tool in READ_ONLY_TOOLS:
        index.setdefault(tool, ("", ()))
    from courtpay_agents.agent.tools.tool_catalog import tool_descriptions

    # Description words are the only part of the index that comes from the
    # MCP snapshot. The switch exists so an eval can measure what that search
    # adds: without a control run, a before/after comparison cannot tell the
    # description matches apart from the harness changes of earlier days.
    descriptions = (
        tool_descriptions()
        if os.environ.get("COURTPAY_ROUTER_DESCRIPTIONS", "on") != "off"
        else {}
    )
    words_by_tool = {
        tool: _description_words(descriptions.get(tool, "")) for tool in index
    }
    # A word in most docstrings ("transfer", "group", "activity") says nothing
    # about which tool is wanted: it would pull the expense tools into every
    # debt question. Keep the words that only one or two tools use — those
    # are the ones a question can mean ("chronological breakdown").
    frequency: dict[str, int] = {}
    for words in words_by_tool.values():
        for word in set(words):
            frequency[word] = frequency.get(word, 0) + 1
    distinctive = {word for word, count in frequency.items() if count <= 3}
    for tool, (owner, hints) in index.items():
        words = tuple(w for w in words_by_tool[tool] if w in distinctive)
        index[tool] = (owner, tuple(dict.fromkeys(hints + words)))
    return index


def _description_words(description: str) -> tuple[str, ...]:
    """The searchable words of one tool description.

    Docstrings are English prose with a ``Returns:`` block; only the words
    that name an action survive ("chronological", "breakdown", "monthly"),
    so a question phrased in the docstring's own vocabulary finds the tool
    even when no module keyword or tool name matches.
    """
    seen: list[str] = []
    for word in re.split(r"[^0-9a-z]+", normalize(description)):
        if len(word) < 3 or word.isdigit() or word in _DESCRIPTION_STOPWORDS:
            continue
        if word not in seen:
            seen.append(word)
    return tuple(seen)


def tool_scores(text: str) -> dict[str, int]:
    """Score every tool against the message.

    A module keyword scores its length, so "công nợ" outweighs "nợ"; a word
    from the tool's own name scores double, which is what separates
    ``get_pairwise_debts`` from the other debt tools when the question says
    "nợ" only.
    """
    scores: dict[str, int] = {}
    for tool, (_module, hints) in tool_index().items():
        name_words = {
            word
            for word in tool.split("_")
            if word and word not in _TOOL_NAME_STOPWORDS
        }
        score = 0
        for hint in hints:
            if not hint:
                continue
            matched = _keyword_match(text, hint)
            if matched is None:
                continue
            score += matched[0] * (2 if hint in name_words else 1)
        if score:
            scores[tool] = score
    return scores


def _ordered_tools(primary_tools: tuple[str, ...], selected: set[str]) -> tuple[str, ...]:
    """Read-only tools first in catalogue order, then the module's write tools.

    Stable order keeps the tool schemas byte-identical between turns, which
    matters for provider prompt caching.
    """
    read_first = tuple(tool for tool in READ_ONLY_TOOLS if tool in selected)
    # Only selected tools reach the model: a read-only question must not
    # leak the leading module's write tools through this ordering step.
    rest = tuple(
        tool
        for tool in primary_tools
        if tool not in READ_ONLY_TOOLS and tool in selected
    )
    return read_first + rest


def _module_route(
    module: str,
    tools_by_module: dict[str, tuple[str, ...]],
    rules_by_module: dict[str, str],
    text: str,
    *,
    widen: bool,
) -> Route:
    """The route for a message that named ``module``.

    An instruction keeps every tool its module owns (writes included) and
    its rules come first. When the turn asks for information, every exposed
    tool is read-only: the leading module keeps only its read tools and the
    rest of the budget is filled with the highest-scoring read-only tools
    across the whole catalogue, up to ``MAX_TURN_TOOLS``. A question can
    therefore look up a second topic but can never trigger a write.
    """
    primary_tools = tools_by_module.get(module, ())
    selected: set[str] = (
        {tool for tool in primary_tools if tool in READ_ONLY_TOOLS}
        if widen
        else set(primary_tools)
    )
    ranked: list[tuple[int, str]] = []
    if widen:
        selected.update(_mentioned_read_tools(text))
        ranked = sorted(
            (
                (score, tool)
                for tool, score in tool_scores(text).items()
                if tool not in selected and tool in READ_ONLY_TOOLS
            ),
            key=lambda item: (-item[0], item[1]),
        )
    budget = max(0, MAX_TURN_TOOLS - len(selected))
    added: list[str] = []
    for _score, tool in ranked:
        if len(added) >= budget:
            break
        selected.add(tool)
        added.append(tool)
    index = tool_index()
    contributing: list[str] = []
    for tool in added:
        owner = index.get(tool, ("", ()))[0]
        if owner and owner != module and owner not in contributing:
            contributing.append(owner)
    rules = [rules_by_module.get(module, "")]
    rules.extend(rules_by_module.get(owner, "") for owner in contributing)
    if contributing:
        rules.append(MULTI_TOPIC_RULE)
    return Route(
        module=module,
        tools=_ordered_tools(primary_tools, selected),
        rules="\n\n".join(part for part in rules if part),
        confidence="multi" if contributing else "high",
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

    A bare confirmation ("xác nhận", "ok xác nhận") continues the module of
    the turn it answers. An explicit debt confirmation ("xác nhận batch",
    "xác nhận settlement") still routes to debt; a confirmation that names a
    module action ("xác nhận tạo expense") routes to that module.

    A message the router cannot place continues the conversation: keep the
    module of the turn it belongs to, so a follow-up keeps that module's write
    tools. A lookup is not a continuation - "danh sách thành viên?" after a
    bill is a question, not a request to write.
    """
    if is_bare_confirmation(message):
        route = continued_route(session_key)
        if route is not None:
            remember_route_module(session_key, route)
            return route

    route = route_message(message, has_images=has_images)
    if route.module is None and not is_lookup(message):
        route = continued_route(session_key) or route
    remember_route_module(session_key, route)
    return route
