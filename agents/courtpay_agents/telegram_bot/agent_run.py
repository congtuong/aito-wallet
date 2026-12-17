"""Running the agent for an incoming Telegram message.

Resolving the session, building the agent, streaming its answer back into
Telegram, and persisting the exchange.
"""

from agno.exceptions import InputCheckError
from agno.media import Image
from agno.models.message import Message
from agno.run.agent import RunEvent
from datetime import datetime, timezone
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes
from typing import Any, Dict, List, NamedTuple
import asyncio
import html
import json
import uuid

from courtpay_agents.telegram_bot.dependencies import deps
from courtpay_agents.telegram_bot.receipt import (
    extract_receipt_digest,
    resolve_receipt_model,
)
from courtpay_agents.telegram_bot.qr_delivery import (
    extract_qr_items,
    format_qr_caption,
)
from courtpay_agents.telegram_bot.vietqr import generate_qr_image_from_payload
from courtpay_agents.telegram_bot.agent_helpers import _is_timeout_error, _is_recoverable_agent_error, _clear_agno_pending_action, _has_retryable_tool_plan, _iterate_agent_stream, _is_error_tool_result
from courtpay_agents.agent.grounding import apply_grounding, exposed_tool_names
import logging
from telegram import Message as TelegramMessage

logger = logging.getLogger("courtpay_agents.telegram_bot.handlers")

class ToolCallTracker:
    """Tracks and formats tool calls for Telegram feedback using robust HTML formatting."""

    def __init__(self):
        self.tool_calls: Dict[str, Dict[str, Any]] = {}
        self.order: List[str] = []

    def add_call(self, call_id: str, name: str, args: Any):
        if call_id not in self.tool_calls:
            self.tool_calls[call_id] = {
                "name": name,
                "args": args,
                "result": None,
                "status": "running",
            }
            self.order.append(call_id)

    def add_result(self, call_id: str, result: Any):
        if call_id in self.tool_calls:
            self.tool_calls[call_id]["result"] = result
            self.tool_calls[call_id]["status"] = "completed"

    def _format_args_line(self, args: Any) -> str:
        """Optional short args preview, truncated and HTML-escaped."""
        try:
            args_str = json.dumps(args, ensure_ascii=False)
        except Exception:
            return ""
        if not args_str or args_str == "{}" or len(args_str) >= 100:
            return ""
        return f"\n   └ 📥 <code>{html.escape(args_str)}</code>"

    def _format_running_call(self, name_esc: str, args: Any) -> str:
        """Format a tool call that is still running."""
        return (
            f"⏳ <b>Đang gọi:</b> <code>{name_esc}</code>"
            f"{self._format_args_line(args)}"
        )

    def _format_call(self, call: Dict[str, Any]) -> str:
        """Format a single tracked tool call."""
        name_esc = html.escape(call["name"])
        args_line = self._format_args_line(call.get("args"))
        if call["status"] == "running":
            return self._format_running_call(name_esc, call.get("args"))

        if _is_error_tool_result(call["result"]):
            return f"❌ <b>Thất bại:</b> <code>{name_esc}</code>{args_line}"
        return f"✅ <b>Thành công:</b> <code>{name_esc}</code>{args_line}"

    def format_for_telegram(self) -> str:
        if not self.order:
            return "🤔 <b>Đang suy nghĩ...</b>"

        text = "🛠 <b>TIẾN TRÌNH XỬ LÝ</b>\n\n"
        text += "\n\n".join(
            self._format_call(self.tool_calls[call_id]) for call_id in self.order
        )
        return text.strip()

class _ResolvedMessageContext(NamedTuple):
    """Values resolved by Phase 1 of Telegram message processing."""

    tenant_id: str
    member_id: str
    member_name: str
    user_id: str | None
    agno_session_id: str
    session_messages: Any
    session_id: str | None
    user_content: str

class _TelegramRunState:
    """Mutable state shared by the agent stream consumer and its error handler."""

    def __init__(self) -> None:
        self.status_msg: TelegramMessage | None = None
        self.tracker = ToolCallTracker()
        self.full_response = ""
        self.last_tracker_text = ""
        # QR results are held until the run finishes, then sent as photos.
        self.qr_items: list[dict] = []
        self.qr_ids: set[tuple[str, str]] = set()
        # Set when the model/provider failed mid-run. agno reports this as a
        # run_error event instead of raising, so without it a dead API key
        # looked exactly like a successful turn.
        self.error_message: str | None = None

async def _reply_unlinked_user(update: Update, context: ContextTypes.DEFAULT_TYPE, chat) -> None:
    """Notify a user whose Telegram account is not linked to a member account."""
    bot_username = context.bot.username or "bot"
    if chat and chat.type in ["group", "supergroup", "channel"]:
        await update.message.reply_text(
            "❌ Tài khoản của bạn chưa được liên kết với hệ thống.\n"
            f"Vui lòng chat riêng với tôi qua @{bot_username} và gửi lệnh /start để liên kết tài khoản."
        )
    else:
        await update.message.reply_text(
            "❌ Tài khoản chưa liên kết. Vui lòng dùng /start để liên kết."
        )

def _session_keys(member_info: dict, chat) -> tuple[str | None, str | None]:
    """The (external_session_key, session_id) pair for this member and chat.

    Group chats use a stable shared external key; DMs use the member's
    per-tenant active session.
    """
    if chat and chat.type in ["group", "supergroup", "channel"]:
        return f"telegram_group:{chat.id}", None

    link = member_info.get("link")
    active_session_id = str(link.active_session_id) if link and link.active_session_id else None
    return None, active_session_id


async def _resolve_agent_session(db, member_info: dict, chat):
    """Resolve (or create) the agent session used for this member and chat."""
    tenant_id_str = str(member_info["tenant_id"])
    member_id_str = str(member_info["id"])

    # Get or create session
    external_session_key, session_id = _session_keys(member_info, chat)

    session = await deps.get_or_create_session(
        db=db,
        tenant_id=tenant_id_str,
        member_id=member_id_str,
        channel="telegram",
        session_id=session_id,
        external_session_key=external_session_key,
    )
    if not external_session_key and not session_id:
        # Auto-set as active session
        link = member_info.get("link")
        if link:
            link.active_session_id = session.id
            await db.flush()

    return tenant_id_str, member_id_str, session, session_id

async def _resolve_message_context(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    chat,
    user_text: str,
    images: list[Image] | None,
) -> _ResolvedMessageContext | None:
    """Phase 1: resolve linked member + agent session and persist the user message.

    Returns None when the message must not be processed any further.
    """
    from courtpay_agents.database import get_db

    async for db in get_db():
        member_info = await deps.get_linked_member(db, update.effective_user.id)

        if not member_info:
            await _reply_unlinked_user(update, context, chat)
            return None

        if member_info.get("requires_tenant_switch"):
            await update.message.reply_text(
                "⚠️ Bạn thuộc nhiều nhóm. Vui lòng dùng /switch để chọn nhóm trước khi chat."
            )
            return None

        tenant_id_str, member_id_str, session, session_id = await _resolve_agent_session(
            db, member_info, chat
        )
        agno_session_id = str(session.id)
        session_row_id = session.id
        await db.commit()
        break  # short transaction closed before any provider call

    link = member_info.get("link")

    # Read the bill outside any database transaction: the vision call can take
    # seconds, and a group chat keeps reading the same session meanwhile.
    user_content = user_text
    if images:
        user_content = f"{user_text}\n\n[Ảnh đính kèm: {len(images)} ảnh]"
        digest = None
        if link and link.user_id:
            async for db in get_db():
                config = await resolve_receipt_model(db, link.user_id)
                break
            if config is not None:
                digest = await extract_receipt_digest(config, link.user_id, images)
        # The photo is in this turn only; save the bill as text so later turns
        # can answer "gồm những gì" from the conversation itself.
        if digest:
            user_content = (
                f"{user_text}\n\n[Ảnh đính kèm: {len(images)} ảnh — "
                f"nội dung trích xuất]\n{digest}"
            )

    async for db in get_db():
        session_messages = await deps.append_session_message(
            db,
            session_row_id,
            {
                "role": "user",
                "content": user_content,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        await db.commit()
        break

    return _ResolvedMessageContext(
        tenant_id=tenant_id_str,
        member_id=member_id_str,
        member_name=member_info.get("member_name") or "",
        user_id=str(link.user_id) if link and link.user_id else None,
        agno_session_id=agno_session_id,
        session_messages=session_messages,
        session_id=session_id,
        user_content=user_content,
    )

async def _create_agent_for_run(
    agno_session_id: str,
    tenant_id_str: str,
    member_id_str: str,
    member_name: str,
    user_text: str,
    chat_id_str: str,
    user_id: str | None = None,
    has_images: bool = False,
):
    """Create the agent in a fresh, short-lived DB session.

    The user's text and name are passed through so the factory routes the
    turn in code. Without them every Telegram turn fell back to the
    read-only tool set, and the assistant could not create anything. A photo
    without a telling caption is a bill, so the picture itself is part of
    the routing signal.
    """
    from courtpay_agents.database import get_db

    async for db in get_db():
        agent = await deps.create_agent(
            session_id=agno_session_id,
            tenant_id=tenant_id_str,
            member_id=member_id_str,
            db=db,
            telegram_chat_id=chat_id_str,
            user_message=user_text,
            has_images=has_images,
            member_name=member_name or None,
            user_id=user_id,
        )
        break

    return agent

async def _agno_has_history(
    agent,
    session_id: str,
    user_id: str | None,
) -> bool:
    """Whether this sender's Agno session read will inject prior runs.

    A Telegram group shares one app session id across linked members, while
    Agno scopes session reads by ``user_id``. The sender who created the Agno
    session row gets its full run history (tool calls, results, reasoning);
    another linked sender can get a miss. Detect that scoped read so callers
    can fall back to the shared app transcript only on a miss, never on a hit.
    """
    from agno.agent import Agent
    from agno.db.base import SessionType

    if isinstance(agent, Agent):
        session = await agent.db.get_session(
            session_id=session_id,
            session_type=SessionType.AGENT,
            user_id=user_id,
            runs_limit=1,
        )
    else:
        # Test doubles expose aget_session; production agents read the DB
        # directly with a bounded one-run query instead of full history.
        session = await agent.aget_session(
            session_id=session_id,
            user_id=user_id,
        )
    return bool(session and getattr(session, "runs", None))

async def _log_agno_precheck(agno_session_id: str) -> None:
    """Pre-check: try to read the Agno session directly to verify DB access."""
    from courtpay_agents.agent.db import get_agno_db

    agno_db = get_agno_db()
    try:
        from agno.db.base import SessionType
        existing = await agno_db.get_session(
            session_id=agno_session_id, session_type=SessionType.AGENT
        )
        logger.info(
            "Telegram pre-check: agno_session_id=%s existing_in_agno_db=%s",
            agno_session_id,
            "YES" if existing else "NO",
        )
    except Exception as e:
        logger.error("Telegram pre-check FAILED: %s", e)

async def _keep_typing(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
) -> None:
    """Refresh the typing indicator while a long run streams.

    Telegram's typing action expires after a few seconds. Refreshing it is
    the quiet alternative to posting a tool-progress message.
    """
    try:
        while True:
            await context.bot.send_chat_action(
                chat_id=chat_id, action=ChatAction.TYPING
            )
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass
    except Exception:
        pass


async def _start_typing_indicator(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Add a thinking reaction and send the typing indicator."""
    if update.message:
        try:
            await update.message.set_reaction(reaction="🤔")
        except Exception:
            pass

        # Cosmetic: a rejected chat action (chat deleted, flood limit) must not
        # abort the turn after the agent already ran — the answer would be lost
        # before it is persisted or sent.
        try:
            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action=ChatAction.TYPING,
            )
        except Exception as exc:
            logger.warning("Typing indicator failed: %s", exc)

def _truncate_progress_text(text: str, limit: int = 3900) -> str:
    """Keep the progress message under Telegram's 4096-character limit.

    Truncation is line-based so an HTML tag or escape is never cut in half.
    """
    if len(text) <= limit:
        return text
    kept: list[str] = []
    size = 0
    for line in text.splitlines():
        if size + len(line) + 1 > limit - 2:
            break
        kept.append(line)
        size += len(line) + 1
    return "\n".join(kept) + "\n…"


async def _refresh_tool_progress(update: Update, state: _TelegramRunState) -> None:
    """Post or edit the Telegram progress message with the tools called so far."""
    if not state.tracker.order:
        return
    text = _truncate_progress_text(state.tracker.format_for_telegram())
    if text == state.last_tracker_text:
        return
    try:
        if state.status_msg is None:
            state.status_msg = await update.message.reply_text(
                text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        else:
            await state.status_msg.edit_text(
                text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        state.last_tracker_text = text
    except Exception as exc:
        logger.warning("Failed to update tool progress message: %s", exc)


async def _handle_tool_call_started(chunk, update: Update, state: _TelegramRunState) -> None:
    """Record and stream a started tool call into the Telegram chat."""
    tool_call = chunk.tool
    if not tool_call:
        return
    state.tracker.add_call(
        tool_call.tool_call_id,
        tool_call.tool_name,
        tool_call.tool_args
    )
    await _refresh_tool_progress(update, state)


def _remember_qr_items(state: _TelegramRunState, tool_name: str, result: Any) -> None:
    """Collect any QR payload carried by a completed tool call.

    Deduplicated by (kind, id) because a retry or an idempotent settlement
    can report the same batch twice.
    """
    for item in extract_qr_items(tool_name, result):
        key = (item["kind"], item["id"])
        if key in state.qr_ids:
            continue
        state.qr_ids.add(key)
        state.qr_items.append(item)


async def _handle_tool_call_completed(chunk, update: Update, state: _TelegramRunState) -> None:
    """Record a tool call's result and refresh the streamed progress message."""
    tool_call = chunk.tool
    if not tool_call:
        return
    state.tracker.add_result(tool_call.tool_call_id, tool_call.result)
    _remember_qr_items(state, tool_call.tool_name, tool_call.result)
    await _refresh_tool_progress(update, state)


async def _consume_agent_stream(
    agent,
    prepared_messages,
    arun_kwargs: dict[str, Any],
    update: Update,
    state: _TelegramRunState,
) -> None:
    """Consume the agent stream, tracking tool calls and collecting response text."""
    async for chunk in _iterate_agent_stream(agent, prepared_messages, arun_kwargs):
        # Handle tool calls
        if chunk.event == RunEvent.tool_call_started:
            await _handle_tool_call_started(chunk, update, state)

        elif chunk.event == RunEvent.tool_call_completed:
            await _handle_tool_call_completed(chunk, update, state)

        # Handle text content
        elif chunk.event == RunEvent.run_content:
            content = deps.extract_response_chunk_content(chunk)
            if content:
                state.full_response += content

        elif chunk.event == RunEvent.run_error:
            state.error_message = (
                getattr(chunk, "content", None)
                or getattr(chunk, "error_type", None)
                or "unknown error"
            )
            logger.error("Telegram agent run failed: %s", state.error_message)

def _is_recoverable_failure(error: Exception) -> bool:
    """Whether a failure should clear the session's pending action."""
    return _is_recoverable_agent_error(error) or _is_timeout_error(error)


async def _maybe_clear_pending_action(agno_session_id: str, error: Exception) -> None:
    """Clear the persisted pending action for recoverable/timeout failures."""
    if not agno_session_id or not _is_recoverable_failure(error):
        return

    try:
        # Preserve retryable recovery plans so the agent can resume on next turn
        if not await _has_retryable_tool_plan(agno_session_id):
            await _clear_agno_pending_action(agno_session_id)
    except Exception as cleanup_error:
        logger.warning(
            "Failed to clear pending action for telegram session %s: %s",
            agno_session_id,
            cleanup_error,
            exc_info=True,
        )

async def _reply_with_text(
    update: Update, status_msg: TelegramMessage | None, text: str
) -> None:
    """Show the text on the status message, or as a new reply."""
    try:
        if status_msg is not None:
            await status_msg.edit_text(text)
        else:
            await update.message.reply_text(text)
    except Exception:
        pass


async def _handle_agent_run_error(
    update: Update,
    error: Exception,
    status_msg: TelegramMessage | None,
    agno_session_id: str,
) -> None:
    """Report an agent run failure and clean up any persisted pending action."""
    logger.error("Error during agent run: %s", error, exc_info=True)
    if isinstance(error, InputCheckError):
        await _reply_with_text(update, status_msg, f"❌ {error.message}")
        return
    await _maybe_clear_pending_action(agno_session_id, error)
    error_text = "❌ Có lỗi xảy ra khi xử lý yêu cầu. Vui lòng thử lại."
    if _is_timeout_error(error):
        error_text = "❌ Hệ thống xử lý quá lâu. Vui lòng thử lại."
    await _reply_with_text(update, status_msg, error_text)

async def _persist_assistant_response(
    session_model,
    agno_session_id: str,
    response_text: str,
) -> None:
    """Phase 3: save the assistant response for this agent session."""
    from courtpay_agents.database import get_db

    async for db in get_db():
        session = await db.get(session_model, uuid.UUID(agno_session_id))
        if session:
            await deps.append_session_message(
                db,
                session.id,
                {
                    "role": "assistant",
                    "content": response_text,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
        await db.commit()
        break

async def _send_final_response(update: Update, state: _TelegramRunState) -> None:
    """Send the final text response, leaving the streamed tool log in place."""
    if state.full_response:
        await update.message.reply_text(
            state.full_response,
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
    elif state.qr_items:
        # The QR photo caption already answers; no extra ack needed.
        return
    elif state.tracker.order and not state.error_message:
        # Tools ran but the model returned no prose — never leave the
        # user with silence now that the progress log is gone.
        await update.message.reply_text(
            "✅ Đã xử lý xong.", parse_mode=ParseMode.MARKDOWN
        )
    else:
        # Nothing was written, nothing was said: the turn failed. A green
        # "Đã xử lý" here is a false acknowledgement - the user believes the
        # expense/payment exists when no tool ran.
        await update.message.reply_text(
            "⚠️ Không xử lý được yêu cầu này. Vui lòng thử lại.",
            parse_mode=ParseMode.MARKDOWN,
        )

async def _set_completion_reaction(update: Update) -> None:
    """Update the message reaction to show completion."""
    if update.message:
        try:
            await update.message.set_reaction(reaction="👍")
        except Exception:
            pass

def _build_agno_messages(
    user_text: str,
    images: list[Image] | None,
    *,
    session_messages: list[dict] | None = None,
    include_app_history: bool = False,
) -> list[Message]:
    """Build the model input for one turn.

    The app session table stores a text-only transcript for the session UI.
    Usually Agno's session DB owns prior history (with tool calls, tool
    results and reasoning) and only the current turn is sent. When Agno's
    scoped session read misses (for example another linked member in a shared
    Telegram group), the shared text transcript is the fallback so the model
    keeps conversation context without duplicating a hit.
    """
    if include_app_history and isinstance(session_messages, list) and session_messages:
        messages = deps.build_agno_messages_from_session(session_messages)
        if messages:
            if images and messages[-1].role == "user":
                messages[-1] = Message(
                    role="user",
                    content=messages[-1].content,
                    images=images,
                )
            return messages
    if images:
        return [Message(role="user", content=user_text, images=images)]
    return [Message(role="user", content=user_text)]


async def _send_qr_photos(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    items: list[dict],
) -> None:
    """Send one QR photo per item to the current chat.

    Telegram is the delivery surface here: the agent's text alone cannot
    be scanned. The caption carries the same information as the web card
    (who, how much, bank, transfer content).
    """
    if not items:
        return

    chat_id = (
        update.effective_chat.id
        if update.effective_chat
        else getattr(update.message, "chat_id", None)
    )
    if chat_id is None:
        return

    for item in items[:8]:
        try:
            photo = generate_qr_image_from_payload(item["qr_payload"])
            await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=format_qr_caption(item),
                parse_mode=ParseMode.HTML,
            )
        except Exception as exc:  # noqa: BLE001 - one bad QR must not drop the answer
            logger.warning("Failed to send QR photo: %s", exc)


async def _finish_agent_run(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    state: _TelegramRunState,
    agno_session_id,
    agent,
) -> None:
    """Persist the answer and tell the user about it."""
    from courtpay_agents.models.agent_session import AgentSession

    # Log session state for history debugging
    logger.info(
        "Telegram agent run complete: session_id=%s runs_in_session=%s",
        agent.session_id,
        len(agent._cached_session.runs) if agent._cached_session else "no_cached_session",
    )

    # ── Phase 3: DB write — save assistant response ──
    # A failed turn has no answer to store; writing "Đã xử lý xong." would
    # feed the next turn a success that never happened.
    response_text = state.full_response.strip()
    if response_text:
        # Streaming sends content before Agno post hooks run, so enforce the
        # grounding rule here before persisting or delivering the answer.
        executed_names = [
            state.tracker.tool_calls[call_id]["name"]
            for call_id in state.tracker.order
            if call_id in state.tracker.tool_calls
        ]
        grounded_text = apply_grounding(
            response_text, executed_names, exposed_tool_names(agent)
        )
        if grounded_text != response_text:
            response_text = grounded_text
            state.full_response = grounded_text
    if response_text:
        await _persist_assistant_response(
            AgentSession,
            agno_session_id,
            response_text,
        )

    # QR images first, then the short prose answer.
    await _send_qr_photos(update, context, state.qr_items)
    await _send_final_response(update, state)

    # Update reaction to show completion
    await _set_completion_reaction(update)


async def _process_user_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_text: str,
    chat,
    images: list[Image] | None = None,
) -> None:
    """Inner logic for processing a text or photo message.

    Separated from handle_text_message so the concurrency lock and top-level
    error handling stay clean.
    """
    chat_id_str = str(chat.id) if chat else str(update.effective_user.id)

    # ── Phase 1: DB read — get member, session, save user message ──
    # Short-lived DB session; released before the long agent run.
    message_context = await _resolve_message_context(update, context, chat, user_text, images)
    if message_context is None:
        return

    # ── Phase 2: Agent run — NO open DB session held ──
    # Create a fresh, short-lived DB session just for agent factory (it may need
    # to resolve API keys), then release it before streaming.
    agent = await _create_agent_for_run(
        message_context.agno_session_id,
        message_context.tenant_id,
        message_context.member_id,
        message_context.member_name,
        user_text,
        chat_id_str,
        message_context.user_id,
        has_images=bool(images),
    )

    agno_has_history = await _agno_has_history(
        agent,
        message_context.agno_session_id,
        message_context.user_id,
    )
    agno_messages = _build_agno_messages(
        message_context.user_content,
        images,
        session_messages=message_context.session_messages,
        include_app_history=not agno_has_history,
    )
    gate_messages = deps.build_agno_messages_from_session(
        message_context.session_messages
    )

    # Code-enforced task planning: inject active task into messages. On an
    # Agno hit only the current turn goes to the model; on a miss the shared
    # app transcript above is the fallback context.
    prepared_messages, session_state, _, task_plan = await deps.prepare_chat_run(
        agent=agent,
        session_id=message_context.session_id,
        messages=agno_messages,
        gate_messages=gate_messages,
    )
    arun_kwargs = {"stream": True, "stream_events": True, "session_state": session_state}

    # Pre-check: try to read the Agno session directly to verify DB access
    await _log_agno_precheck(message_context.agno_session_id)

    # Add reaction and send typing indicator
    await _start_typing_indicator(update, context)

    state = _TelegramRunState()
    typing_task = asyncio.create_task(
        _keep_typing(context, update.effective_chat.id)
    )

    try:
        # Get response from agent with streaming to capture tool calls
        await _consume_agent_stream(agent, prepared_messages, arun_kwargs, update, state)

    except Exception as e:
        await _handle_agent_run_error(
            update,
            e,
            None,
            message_context.agno_session_id,
        )
        return

    finally:
        typing_task.cancel()

    await _finish_agent_run(
        update, context, state, message_context.agno_session_id, agent
    )
