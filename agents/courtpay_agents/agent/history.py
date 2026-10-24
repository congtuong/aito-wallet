"""History hydration helpers for agent runs."""

from typing import Any

from agno.models.message import Message


def build_agno_messages_from_session(session_messages: list[dict[str, Any]]) -> list[Message]:
    """Convert app-level session messages to Agno Message objects.

    Only user and assistant messages are included; metadata like timestamps
    is stripped so the result can be passed directly to agent.arun(input=...).
    """
    result: list[Message] = []
    for msg in session_messages:
        role = msg.get("role")
        content = msg.get("content")
        if role in ("user", "assistant") and isinstance(content, str):
            result.append(Message(role=role, content=content))
    return result
