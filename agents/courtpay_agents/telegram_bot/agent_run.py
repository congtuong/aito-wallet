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
import html
import json
import uuid

from courtpay_agents.telegram_bot.dependencies import deps
from courtpay_agents.telegram_bot.agent_helpers import _is_timeout_error, _is_recoverable_agent_error, _clear_agno_pending_action, _has_retryable_tool_plan, _iterate_agent_stream, _is_error_tool_result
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

    def _format_running_call(self, name_esc: str, args: Any) -> str:
        """Format a tool call that is still running (with its optional args preview)."""
        text = f"⏳ <b>Đang gọi:</b> <code>{name_esc}</code>\n"
        try:
            args_str = json.dumps(args, ensure_ascii=False)
            if len(args_str) < 100:
                args_esc = html.escape(args_str)
                text += f"   └ 📥 <code>{args_esc}</code>\n"
        except Exception:
            pass
        return text

    def _format_call(self, call: Dict[str, Any]) -> str:
        """Format a single tracked tool call."""
        name_esc = html.escape(call["name"])
        if call["status"] == "running":
            return self._format_running_call(name_esc, call["args"])

        if _is_error_tool_result(call["result"]):
            return f"❌ <b>Thất bại:</b> <code>{name_esc}</code>\n"
        return f"✅ <b>Thành công:</b> <code>{name_esc}</code>\n"

    def format_for_telegram(self) -> str:
        if not self.order:
            return "🤔 <b>Đang suy nghĩ...</b>"

        text = "🛠 <b>TIẾN TRÌNH XỬ LÝ</b>\n\n"
        for call_id in self.order:
            text += self._format_call(self.tool_calls[call_id]) + "\n"
        return text.strip()

class _ResolvedMessageContext(NamedTuple):
    """Values resolved by Phase 1 of Telegram message processing."""

    tenant_id: str
    member_id: str
    agno_session_id: str
    session_messages: Any
    session_id: str | None

class _TelegramRunState:
    """Mutable state shared by the agent stream consumer and its error handler."""

    def __init__(self) -> None:
        self.status_msg: TelegramMessage | None = None
        self.tracker = ToolCallTracker()
        self.full_response = ""
        self.last_tracker_text = ""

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

        # Save user message
        user_content = user_text
        if images:
            user_content = f"{user_text}\n\n[Ảnh đính kèm: {len(images)} ảnh]"

        await deps.save_message(
            db,
            session,
            {
                "role": "user",
                "content": user_content,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        await db.commit()
        break  # exit async-for; session is committed

    # Capture message history before session object goes out of scope
    return _ResolvedMessageContext(
        tenant_id=tenant_id_str,
        member_id=member_id_str,
        agno_session_id=agno_session_id,
        session_messages=session.messages,
        session_id=session_id,
    )

async def _create_agent_for_run(
    agno_session_id: str,
    tenant_id_str: str,
    member_id_str: str,
    chat_id_str: str,
):
    """Create the agent in a fresh, short-lived DB session."""
    from courtpay_agents.database import get_db

    async for db in get_db():
        agent = await deps.create_agent(
            session_id=agno_session_id,
            tenant_id=tenant_id_str,
            member_id=member_id_str,
            db=db,
            telegram_chat_id=chat_id_str,
        )
        break

    return agent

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

async def _start_typing_indicator(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Add a thinking reaction and send the typing indicator."""
    if update.message:
        try:
            await update.message.set_reaction(reaction="🤔")
        except Exception:
            pass

        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id,
            action=ChatAction.TYPING
        )

async def _apply_tracker_status(
    update: Update,
    status_msg: TelegramMessage | None,
    current_text: str,
) -> TelegramMessage | None:
    """Write the tracker text to the status message, creating it on first use."""
    if status_msg is None:
        return await update.message.reply_text(current_text, parse_mode=ParseMode.HTML)

    await status_msg.edit_text(current_text, parse_mode=ParseMode.HTML)
    return status_msg

async def _sync_tracker_status(update: Update, state: _TelegramRunState) -> None:
    """Push the tracker text to the status message when it changed."""
    current_text = state.tracker.format_for_telegram()
    if current_text == state.last_tracker_text:
        return

    try:
        state.status_msg = await _apply_tracker_status(update, state.status_msg, current_text)
        state.last_tracker_text = current_text
    except Exception:
        pass

async def _handle_tool_call_started(chunk, update: Update, state: _TelegramRunState) -> None:
    """Record a tool call and refresh the tracker."""
    tool_call = chunk.tool
    if not tool_call:
        return
    state.tracker.add_call(
        tool_call.tool_call_id,
        tool_call.tool_name,
        tool_call.tool_args
    )
    await _sync_tracker_status(update, state)


async def _handle_tool_call_completed(chunk, update: Update, state: _TelegramRunState) -> None:
    """Record a tool call's result and refresh the tracker."""
    tool_call = chunk.tool
    if not tool_call:
        return
    state.tracker.add_result(tool_call.tool_call_id, tool_call.result)
    await _sync_tracker_status(update, state)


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
            await deps.save_message(
                db,
                session,
                {
                    "role": "assistant",
                    "content": response_text,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
        await db.commit()
        break

async def _finalize_status_message(update: Update, state: _TelegramRunState) -> None:
    """Update the status message to its final state."""
    final_tracker_text = state.tracker.format_for_telegram()
    if state.tracker.order:
        try:
            completion_text = f"{final_tracker_text}\n\n✅ <b>Hoàn thành</b>"
            if state.status_msg is not None:
                await state.status_msg.edit_text(completion_text, parse_mode=ParseMode.HTML)
            else:
                await update.message.reply_text(completion_text, parse_mode=ParseMode.HTML)
        except Exception:
            pass

async def _send_final_response(update: Update, state: _TelegramRunState) -> None:
    """Send the final text response (or the fallback acknowledgement)."""
    if state.full_response:
        await update.message.reply_text(
            state.full_response,
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
    elif not state.tracker.order:
        # Fallback if no content and no tools
        await update.message.reply_text("✅ Đã xử lý yêu cầu của bạn.", parse_mode=ParseMode.MARKDOWN)

async def _set_completion_reaction(update: Update) -> None:
    """Update the message reaction to show completion."""
    if update.message:
        try:
            await update.message.set_reaction(reaction="👍")
        except Exception:
            pass

def _build_agno_messages(
    session_messages, user_text: str, images: list[Image] | None
) -> list[Message]:
    """The conversation history, with the photo payload attached."""
    # Build explicit message history from app's session store so Agno DB
    # failures don't erase conversation context.
    agno_messages = deps.build_agno_messages_from_session(session_messages)
    if images and agno_messages and agno_messages[-1].role == "user":
        # Replace annotated text with original text + actual image payload
        agno_messages[-1] = Message(role="user", content=user_text, images=images)
    return agno_messages


async def _finish_agent_run(
    update: Update,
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
    response_text = state.full_response.strip() or "✅ Đã xử lý xong."
    await _persist_assistant_response(
        AgentSession,
        agno_session_id,
        response_text,
    )

    # Update status message to final state
    await _finalize_status_message(update, state)

    # Send final text response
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
        chat_id_str,
    )

    agno_messages = _build_agno_messages(
        message_context.session_messages, user_text, images
    )

    # Code-enforced task planning: inject active task into messages
    prepared_messages, session_state, _, task_plan = await deps.prepare_chat_run(
        agent=agent,
        session_id=message_context.session_id,
        messages=agno_messages,
    )
    arun_kwargs = {"stream": True, "stream_events": True, "session_state": session_state}

    # Pre-check: try to read the Agno session directly to verify DB access
    await _log_agno_precheck(message_context.agno_session_id)

    # Add reaction and send typing indicator
    await _start_typing_indicator(update, context)

    state = _TelegramRunState()

    try:
        # Get response from agent with streaming to capture tool calls
        await _consume_agent_stream(agent, prepared_messages, arun_kwargs, update, state)

    except Exception as e:
        await _handle_agent_run_error(
            update,
            e,
            state.status_msg,
            message_context.agno_session_id,
        )
        return

    await _finish_agent_run(
        update, state, message_context.agno_session_id, agent
    )
