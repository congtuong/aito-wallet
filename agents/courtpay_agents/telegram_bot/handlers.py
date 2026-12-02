"""The Telegram bot's message handlers.

The handlers themselves live in the modules that match their concern:

- ``session_commands`` — ``/start``, ``/help``, ``/switch``, ``/sessions``,
  ``/new``, ``/delete``
- ``callbacks`` — the inline buttons those commands render
- ``messages`` — an incoming message that is not a command
- ``media`` — an incoming photo
- ``agent_run`` — running the agent and streaming its answer back
- ``agent_helpers`` — error classification and the agent's event stream

This module is the façade the rest of the service imports. It holds the
collaborators the tests patch (``get_linked_member``, ``create_agent``, …)
and re-exports the handler entry points, so
``from courtpay_agents.telegram_bot.handlers import handle_start`` keeps
working.
"""

import asyncio
import logging
from collections import defaultdict

# The collaborators below are the names the tests patch on this module, so
# they must stay importable here even though the handler modules resolve
# them at call time (see courtpay_agents.telegram_bot.common).
from courtpay_agents.agent.agui.utils import extract_response_chunk_content  # noqa: F401
from courtpay_agents.agent.execution.loop import prepare_chat_run  # noqa: F401
from courtpay_agents.agent.execution.state import clear_persisted_pending_action  # noqa: F401
from courtpay_agents.agent.factory import create_agent  # noqa: F401
from courtpay_agents.agent.history import build_agno_messages_from_session  # noqa: F401
from courtpay_agents.agent.session import (  # noqa: F401
    create_new_session,
    delete_session,
    get_or_create_session,
    get_sessions_for_member,
    append_session_message,
)
from courtpay_agents.config import settings  # noqa: F401
from courtpay_agents.telegram_bot.auth import (  # noqa: F401
    get_linked_member,
    get_user_tenants,
    set_active_session,
    set_active_tenant,
)

# Importing the handler modules registers their entry points here.
from courtpay_agents.telegram_bot.agent_run import (  # noqa: F401
    ToolCallTracker,
    _process_user_message,
)
from courtpay_agents.telegram_bot.callbacks import (  # noqa: F401
    handle_callback,
)
from courtpay_agents.telegram_bot.media import (  # noqa: F401
    handle_photo_message,
)
from courtpay_agents.telegram_bot.messages import (  # noqa: F401
    handle_text_message,
    handle_unregistered_or_non_text,
)
from courtpay_agents.telegram_bot.session_commands import (  # noqa: F401
    handle_delete_session,
    handle_help,
    handle_new_session,
    handle_sessions,
    handle_start,
    handle_switch,
)

logger = logging.getLogger(__name__)

# How long to wait for the next chunk of the agent's answer. The timeout
# tests patch this attribute; the agent's stream reads it at call time.
STREAM_CHUNK_TIMEOUT_SECONDS = settings.AGENT_STREAM_CHUNK_TIMEOUT_SECONDS

# Per-user lock to prevent concurrent message processing.
# When a user sends a message while a previous one is being processed,
# the new message is rejected with a "please wait" notice. The text path
# and the photo path share ONE registry, so a user cannot run both at
# once.
_user_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


def user_lock(user_id: int) -> asyncio.Lock:
    """The lock that serializes one user's messages."""
    return _user_locks[user_id]


def process_user_message(*args, **kwargs):
    """Run the agent for one incoming message.

    Calls ``_process_user_message`` — the name the tests patch — so that a
    patched agent run is the one that actually runs.
    """
    return _process_user_message(*args, **kwargs)


def stream_chunk_timeout_seconds():
    """How long to wait for the next chunk of the agent's answer."""
    return STREAM_CHUNK_TIMEOUT_SECONDS


__all__ = [
    "ToolCallTracker",
    "handle_callback",
    "handle_delete_session",
    "handle_help",
    "handle_new_session",
    "handle_photo_message",
    "handle_sessions",
    "handle_start",
    "handle_switch",
    "handle_text_message",
    "handle_unregistered_or_non_text",
    "process_user_message",
    "stream_chunk_timeout_seconds",
    "user_lock",
]
