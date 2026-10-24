"""Tests for history hydration helpers."""

from agno.models.message import Message

from courtpay_agents.agent.history import build_agno_messages_from_session


def test_build_agno_messages_from_session_filters_roles() -> None:
    session_messages = [
        {"role": "user", "content": "Hello", "timestamp": "2024-01-01T00:00:00Z"},
        {"role": "assistant", "content": "Hi there", "timestamp": "2024-01-01T00:00:01Z"},
        {"role": "system", "content": "You are a bot"},
        {"role": "tool", "content": "tool result"},
    ]

    result = build_agno_messages_from_session(session_messages)

    assert len(result) == 2
    assert all(isinstance(m, Message) for m in result)
    assert result[0].role == "user"
    assert result[0].content == "Hello"
    assert result[1].role == "assistant"
    assert result[1].content == "Hi there"


def test_build_agno_messages_from_session_ignores_none_content() -> None:
    session_messages = [
        {"role": "user", "content": None},
        {"role": "assistant", "content": "reply"},
    ]

    result = build_agno_messages_from_session(session_messages)

    assert len(result) == 1
    assert result[0].role == "assistant"


def test_build_agno_messages_from_session_empty_list() -> None:
    assert build_agno_messages_from_session([]) == []
