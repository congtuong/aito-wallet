"""The AG-UI event buffer and the text content carried by an Agno chunk.

Leaf module: the event builders import these, never each other.
"""
from dataclasses import dataclass
from typing import Any, Set
import uuid

from agno.run.agent import RunContentEvent
from agno.run.team import RunContentEvent as TeamRunContentEvent
from agno.utils.message import get_text_from_message

# Sentinel for "no value found" — distinct from a legitimately falsy value.
_NOT_FOUND = object()


@dataclass
class EventBuffer:
    """Buffer to manage event ordering constraints, relevant when mapping Agno responses to AG-UI events."""

    active_tool_call_ids: Set[str]  # All currently active tool calls
    ended_tool_call_ids: Set[str]  # All tool calls that have ended
    current_text_message_id: str = (
        ""  # ID of the current text message context (for tool call parenting)
    )
    next_text_message_id: str = ""  # Pre-generated ID for the next text message
    pending_tool_calls_parent_id: str = ""  # Parent message ID for pending tool calls

    def __init__(self):
        self.active_tool_call_ids = set()
        self.ended_tool_call_ids = set()
        self.current_text_message_id = ""
        self.next_text_message_id = str(uuid.uuid4())
        self.pending_tool_calls_parent_id = ""

    def start_tool_call(self, tool_call_id: str) -> None:
        """Start a new tool call."""
        self.active_tool_call_ids.add(tool_call_id)

    def end_tool_call(self, tool_call_id: str) -> None:
        """End a tool call."""
        self.active_tool_call_ids.discard(tool_call_id)
        self.ended_tool_call_ids.add(tool_call_id)

    def start_text_message(self) -> str:
        """Start a new text message and return its ID."""
        # Use the pre-generated next ID as current, and generate a new next ID
        self.current_text_message_id = self.next_text_message_id
        self.next_text_message_id = str(uuid.uuid4())
        return self.current_text_message_id

    def get_parent_message_id_for_tool_call(self) -> str:
        """Get the message ID to use as parent for tool calls."""
        # If we have a pending parent ID set (from text message end), use that
        if self.pending_tool_calls_parent_id:
            return self.pending_tool_calls_parent_id
        # Otherwise use current text message ID
        return self.current_text_message_id

    def set_pending_tool_calls_parent_id(self, parent_id: str) -> None:
        """Set the parent message ID for upcoming tool calls."""
        self.pending_tool_calls_parent_id = parent_id

    def clear_pending_tool_calls_parent_id(self) -> None:
        """Clear the pending parent ID when a new text message starts."""
        self.pending_tool_calls_parent_id = ""


def _member_response_content(member_resp: Any) -> str:
    """The content of one team-member response event."""
    if isinstance(member_resp, RunContentEvent):
        return extract_response_chunk_content(member_resp)
    if isinstance(member_resp, TeamRunContentEvent):
        return extract_team_response_chunk_content(member_resp)
    return ""


def _collect_team_member_contents(response: TeamRunContentEvent) -> list[str]:
    """The contents of the team members' responses."""
    members_content = []
    if hasattr(response, "member_responses") and response.member_responses:  # type: ignore
        for member_resp in response.member_responses:  # type: ignore
            member_content = _member_response_content(member_resp)
            if member_content:
                members_content.append(f"Team member: {member_content}")
    return members_content


def extract_team_response_chunk_content(response: TeamRunContentEvent) -> str:
    """Given a response stream chunk, find and extract the content."""

    # Handle Team members' responses
    members_content = _collect_team_member_contents(response)
    members_response = "\n".join(members_content) if members_content else ""

    # Handle structured outputs
    main_content = (
        get_text_from_message(response.content) if response.content is not None else ""
    )

    return main_content + members_response


def _is_assistant_message_with_content(msg: Any) -> bool:
    """True for an assistant message that carries content."""
    return (
        hasattr(msg, "role")
        and msg.role == "assistant"
        and hasattr(msg, "content")
        and msg.content
    )


def _latest_assistant_message_text(response: RunContentEvent) -> Any:
    """The text of the latest assistant message, or `_NOT_FOUND`."""
    if hasattr(response, "messages") and response.messages:  # type: ignore
        for msg in reversed(response.messages):  # type: ignore
            if _is_assistant_message_with_content(msg):
                # Handle structured outputs from messages
                return get_text_from_message(msg.content)

    return _NOT_FOUND


def extract_response_chunk_content(response: RunContentEvent) -> str:
    """Given a response stream chunk, find and extract the content."""

    message_text = _latest_assistant_message_text(response)
    if message_text is not _NOT_FOUND:
        return message_text

    # Handle structured outputs
    return (
        get_text_from_message(response.content) if response.content is not None else ""
    )
