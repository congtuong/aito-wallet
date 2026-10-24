"""Driving the assistant: one turn over the real AG-UI endpoint.

The harness talks to the same endpoint the frontend uses, so the routing,
the tool scoping, the prompt and the memory layer are all the production
ones. Nothing is mocked: a trial that passes here is a behaviour the user
gets.
"""
from __future__ import annotations

import base64
import json
import logging
import mimetypes
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness.graders import Trial
from harness.spec import Eval

_log = logging.getLogger(__name__)

AGUI_URL = os.environ.get("AGUI_URL", "http://localhost:8001/agui")

# Where an eval's `images` entries are resolved from.
_IMAGE_ROOTS = (
    Path(__file__).resolve().parent.parent,  # agents/
    Path(__file__).resolve().parent.parent.parent,  # repository root
)


class SetupError(RuntimeError):
    """Raised when a trial cannot start (no member, no token, no server)."""


@dataclass
class TurnOutcome:
    """What one turn of an eval did."""

    user_msg: str
    tools: list[str]
    text: str
    duration_s: float
    error: str | None = None


def resolve_image(value: str) -> tuple[str, str]:
    """Return (base64 payload, mime type) for an eval image reference.

    A reference is either a path (resolved against the agents directory
    and the repository root) or a base64 payload that is used as is.
    """
    for root in _IMAGE_ROOTS:
        candidate = (root / value).resolve()
        if candidate.is_file():
            mime = mimetypes.guess_type(candidate.name)[0] or "image/png"
            return base64.b64encode(candidate.read_bytes()).decode(), mime
    # Not a file: assume the eval already carries base64.
    return value, "image/png"


def build_message(user_msg: str, images: list[str] | None) -> Any:
    """Build the AG-UI user message, with the image parts when there are any."""
    if not images:
        return user_msg
    parts: list[dict[str, Any]] = [{"type": "text", "text": user_msg}]
    for image in images:
        payload, mime = resolve_image(image)
        parts.append(
            {
                "type": "image",
                "source": {"type": "data", "value": payload, "mime_type": mime},
            }
        )
    return parts


async def user_id_for_member(member_id: str) -> str | None:
    """The user id behind a member row, read with raw SQL."""
    from sqlalchemy import text

    from courtpay_agents.database import async_session_maker

    async with async_session_maker() as db:
        result = await db.execute(
            text("SELECT user_id FROM tenant_members WHERE id = :mid"),
            {"mid": member_id},
        )
        row = result.fetchone()
        return str(row[0]) if row and row[0] else None


async def auth_token(member_id: str) -> str:
    """Mint a JWT for the member, the way the backend would."""
    import jwt

    from courtpay_agents.config import settings

    user_id = await user_id_for_member(member_id)
    if user_id is None:
        raise SetupError(f"member {member_id} has no linked user — cannot authenticate")
    return jwt.encode(
        {"sub": user_id, "exp": int(time.time()) + 3600},
        settings.JWT_SECRET,
        algorithm="HS256",
    )


# Marker for "this SSE line carries no event".
_NO_EVENT = object()


def _build_body(
    thread_id: str,
    tenant_id: str,
    user_msg: str,
    images: list[str] | None,
) -> dict[str, Any]:
    """The AG-UI request body for one user message."""
    return {
        "threadId": thread_id,
        "runId": str(uuid.uuid4()),
        "state": {"tenant_id": tenant_id},
        "messages": [
            {
                "id": str(uuid.uuid4()),
                "role": "user",
                "content": build_message(user_msg, images),
            }
        ],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }


def _parse_event(line: str) -> Any:
    """The event carried by one SSE line, or `_NO_EVENT` when there is none."""
    if not line.startswith("data: "):
        return _NO_EVENT
    try:
        return json.loads(line[6:])
    except json.JSONDecodeError:
        return _NO_EVENT


def _apply_tool_call_args(
    event: dict[str, Any],
    args_by_call: dict[str, dict[str, Any]],
) -> None:
    """Fold one TOOL_CALL_ARGS event into the collected tool arguments."""
    call_id = event.get("toolCallId") or ""
    delta = event.get("delta")
    if isinstance(delta, dict):
        args_by_call.setdefault(call_id, {}).update(delta)
    elif isinstance(delta, str) and delta.strip().startswith("{"):
        try:
            args_by_call.setdefault(call_id, {}).update(json.loads(delta))
        except json.JSONDecodeError:
            pass


def _apply_text_delta(
    event: dict[str, Any],
    text_parts: list[str],
) -> None:
    """Fold one TEXT_MESSAGE_CONTENT event into the assistant text."""
    delta = event.get("delta")
    if isinstance(delta, str):
        text_parts.append(delta)
    elif isinstance(delta, dict) and delta.get("content"):
        text_parts.append(delta["content"])


def _apply_event(
    event: dict[str, Any],
    tools: list[str],
    args_by_call: dict[str, dict[str, Any]],
    text_parts: list[str],
) -> str | None:
    """Fold one event into the turn state; returns a RUN_ERROR message."""
    kind = event.get("type")
    if kind == "TOOL_CALL_START":
        _apply_tool_call_start(event, tools, args_by_call)
    elif kind == "TOOL_CALL_ARGS":
        _apply_tool_call_args(event, args_by_call)
    elif kind == "TEXT_MESSAGE_CONTENT":
        _apply_text_delta(event, text_parts)
    elif kind == "RUN_ERROR":
        return str(event.get("message"))[:200]
    return None


def _apply_tool_call_start(
    event: dict[str, Any],
    tools: list[str],
    args_by_call: dict[str, dict[str, Any]],
) -> None:
    """Fold one TOOL_CALL_START event into the collected tool calls."""
    name = event.get("toolCallName") or "?"
    tools.append(name)
    args_by_call[event.get("toolCallId") or name] = {"__tool__": name}


async def drive_turn(
    client: Any,
    *,
    tenant_id: str,
    thread_id: str,
    user_msg: str,
    token: str,
    images: list[str] | None = None,
) -> tuple[list[str], str, float, str | None]:
    """Send one message to the AG-UI endpoint and read what happened.

    Returns (tool names, tool arguments, assistant text, seconds, error).
    """
    body = _build_body(thread_id, tenant_id, user_msg, images)
    headers = {"Authorization": f"Bearer {token}"}
    tools: list[str] = []
    tool_args: list[dict[str, Any]] = []
    args_by_call: dict[str, dict[str, Any]] = {}
    text_parts: list[str] = []
    error: str | None = None
    started = time.perf_counter()

    try:
        async with client.stream(
            "POST", AGUI_URL, json=body, headers=headers, timeout=180.0
        ) as response:
            if response.status_code != 200:
                payload = await response.aread()
                return tools, tool_args, "", time.perf_counter() - started, (
                    f"HTTP {response.status_code}: {payload[:200]!r}"
                )
            error = await _read_stream(response, tools, args_by_call, text_parts)
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {str(exc)[:200]}"

    tool_args = list(args_by_call.values())
    return (
        tools,
        tool_args,
        "".join(text_parts).strip(),
        time.perf_counter() - started,
        error,
    )


async def _read_stream(
    response: Any,
    tools: list[str],
    args_by_call: dict[str, dict[str, Any]],
    text_parts: list[str],
) -> str | None:
    """Read the SSE stream of one turn; returns the RUN_ERROR message, if any."""
    error: str | None = None
    async for line in response.aiter_lines():
        event = _parse_event(line)
        if event is _NO_EVENT:
            continue
        event_error = _apply_event(event, tools, args_by_call, text_parts)
        if event_error is not None:
            error = event_error
    return error


async def run_trial(
    eval_: Eval,
    *,
    tenant_id: str,
    member_id: str,
    token: str,
    client: Any,
) -> Trial:
    """Run one trial of an eval: every turn in order, one session."""
    trial = Trial(eval_id=eval_.id)
    thread_id = f"harness-{eval_.id}-{uuid.uuid4().hex[:8]}"
    for turn in eval_.turns:
        if turn.delay_seconds:
            import asyncio

            await asyncio.sleep(turn.delay_seconds)
        tools, tool_args, text, duration, error = await drive_turn(
            client,
            tenant_id=tenant_id,
            thread_id=thread_id,
            user_msg=turn.user_msg,
            token=token,
            images=turn.images or None,
        )
        trial.tools_per_turn.append(tools)
        trial.tool_args_per_turn.append(tool_args)
        trial.answers.append(text)
        trial.durations.append(duration)
        trial.errors.append(error)
    return trial
