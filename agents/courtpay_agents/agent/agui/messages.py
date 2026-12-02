"""AG-UI messages → Agno messages.

Converts the incoming AG-UI message list into the Agno message list the
agent expects, including the multi-part image payloads and the
backward-compatible `image` field.
"""
import base64
import binascii

from ag_ui.core.types import Message as AGUIMessage
from agno.media import Image
from agno.models.message import Message


def _agno_tool_message(msg: AGUIMessage) -> Message:
    """Agno message for an AG-UI tool-role message."""
    return Message(role="tool", tool_call_id=msg.tool_call_id, content=msg.content)


def _agno_assistant_message(msg: AGUIMessage) -> Message:
    """Agno message for an AG-UI assistant-role message."""
    tool_calls = None
    if msg.tool_calls:
        tool_calls = [call.model_dump() for call in msg.tool_calls]
    return Message(
        role="assistant",
        content=msg.content,
        tool_calls=tool_calls,
    )


def _agno_user_message(msg: AGUIMessage) -> Message:
    """Agno message for an AG-UI user-role message."""
    user_content, user_images = _extract_user_content_and_images(msg)
    message_kwargs = {"role": "user", "content": user_content}
    if user_images:
        message_kwargs["images"] = user_images
    return Message(**message_kwargs)


def _agno_message_from_agui(msg: AGUIMessage) -> Message | None:
    """Convert one AG-UI message to its Agno counterpart (None if unsupported)."""
    if msg.role == "tool":
        return _agno_tool_message(msg)
    if msg.role == "assistant":
        return _agno_assistant_message(msg)
    if msg.role == "user":
        return _agno_user_message(msg)
    return None


def convert_agui_messages_to_agno_messages(
    messages: list[AGUIMessage],
) -> list[Message]:
    """Convert AG-UI messages to Agno messages.

    Sanitizes the message list to ensure every assistant tool_call has a
    corresponding tool result message, preventing OpenAI 400 errors.
    """
    result = []
    for msg in messages:
        converted = _agno_message_from_agui(msg)
        if converted is not None:
            result.append(converted)

    _drop_historical_images(result)
    _sanitize_tool_call_messages(result)
    return result


def _drop_historical_images(messages: list[Message]) -> None:
    """Keep image bytes only on the turn being answered.

    Two sources can feed pixels to the model: this request, because a browser
    keeps the whole conversation and re-sends it, and the agent's session
    history. This drops the request's copies of earlier turns; ``create_agent``
    sets ``store_media=False`` for the session's. Each image costs 4/3 of its
    bytes again in the provider request, so only the current turn pays.
    """
    last_user_index = -1
    for index, msg in enumerate(messages):
        if msg.role == "user":
            last_user_index = index

    for index, msg in enumerate(messages):
        if index != last_user_index and msg.images:
            msg.images = None


def _answered_tool_call_ids(messages: list[Message]) -> set[str]:
    """Collect all tool_call_ids that have matching tool result messages."""
    answered_ids: set[str] = set()
    for msg in messages:
        if msg.role == "tool" and msg.tool_call_id:
            answered_ids.add(msg.tool_call_id)
    return answered_ids


def _answered_tool_calls(msg: Message, answered_ids: set[str]) -> list:
    """The tool_calls of `msg` that have a matching tool result."""
    return [
        tc for tc in msg.tool_calls
        if tc.get("id") in answered_ids
    ]


def _strip_orphaned_tool_calls(msg: Message, answered_ids: set[str]) -> None:
    """Drop the tool_calls of an assistant message that lack tool results."""
    if msg.role == "assistant" and msg.tool_calls:
        remaining = _answered_tool_calls(msg, answered_ids)
        if len(remaining) == len(msg.tool_calls):
            return  # all answered, nothing to do
        if remaining:
            msg.tool_calls = remaining
        else:
            # No tool results exist for any of these tool_calls — drop them
            msg.tool_calls = None


def _sanitize_tool_call_messages(messages: list[Message]) -> None:
    """Strip orphaned tool_calls from assistant messages that lack matching tool results.

    OpenAI requires every assistant message with tool_calls to be followed by
    tool messages for each tool_call_id.  If the frontend sends an incomplete
    sequence (e.g. after a page refresh or interrupted run), this prevents the
    400 error by removing the dangling tool_calls.
    """
    # Collect all tool_call_ids that have matching tool result messages
    answered_ids = _answered_tool_call_ids(messages)

    # Strip tool_calls from assistant messages whose ids have no results
    for msg in messages:
        _strip_orphaned_tool_calls(msg, answered_ids)


def _text_from_content_part(part: object) -> str | None:
    """The text carried by a text part of a multi-part message."""
    if _get_value(part, "type") != "text":
        return None
    text = _get_value(part, "text")
    if isinstance(text, str) and text.strip():
        return text
    return None


def _image_from_content_part(part: object) -> Image | None:
    """The image carried by an image part of a multi-part message."""
    if _get_value(part, "type") != "image":
        return None
    return _image_from_source(_get_value(part, "source"))


def _text_parts_from_content_list(content: list) -> list[str]:
    """The text parts of a multi-part message content."""
    text_parts: list[str] = []
    for part in content:
        text = _text_from_content_part(part)
        if text is not None:
            text_parts.append(text)
    return text_parts


def _image_parts_from_content_list(content: list) -> list[Image]:
    """The image parts of a multi-part message content."""
    images: list[Image] = []
    for part in content:
        image = _image_from_content_part(part)
        if image is not None:
            images.append(image)
    return images


def _text_from_string_content(content: str) -> list[str]:
    """The text parts of a plain-string message content."""
    return [content] if content.strip() else []


def _legacy_image_for_message(msg: AGUIMessage) -> Image | None:
    """The image of the backward-compatible `image` payload of a message."""
    # Backward-compatible shape used by CopilotKit conversion in some paths:
    # {"role": "user", "content": "", "image": {"format": "png", "bytes": "..."}}
    legacy_image = _get_value(msg, "image")
    if legacy_image:
        return _image_from_legacy_payload(legacy_image)
    return None


def _extract_user_content_and_images(msg: AGUIMessage) -> tuple[str, list[Image]]:
    """Extract normalized text and images from AGUI user message payload."""
    text_parts: list[str] = []
    images: list[Image] = []

    content = getattr(msg, "content", "")
    if isinstance(content, str):
        text_parts = _text_from_string_content(content)
    elif isinstance(content, list):
        text_parts = _text_parts_from_content_list(content)
        images = _image_parts_from_content_list(content)

    legacy_image = _legacy_image_for_message(msg)
    if legacy_image is not None:
        images.append(legacy_image)

    return "\n".join(text_parts).strip(), images


def _is_usable_image_value(value: object) -> bool:
    """True for a non-empty base64/url payload string."""
    return isinstance(value, str) and bool(value.strip())


def _source_mime_type(source: object) -> object:
    """The mime type of an image source."""
    return _get_value(source, "mime_type") or _get_value(source, "mimeType")


def _image_from_url_source(value: object, mime_type: object) -> Image | None:
    """Image built from a url image source."""
    if not _is_usable_image_value(value):
        return None
    return Image(url=value, mime_type=mime_type)


def _image_from_data_source(value: object, mime_type: object) -> Image | None:
    """Image built from a base64 data image source."""
    if not _is_usable_image_value(value):
        return None
    return Image(content=_decode_base64(value), mime_type=mime_type)


def _image_from_source(source: object) -> Image | None:
    source_type = _get_value(source, "type")
    value = _get_value(source, "value")
    mime_type = _source_mime_type(source)

    if source_type == "url":
        return _image_from_url_source(value, mime_type)

    if source_type == "data":
        return _image_from_data_source(value, mime_type)

    return None


def _image_from_legacy_payload(payload: object) -> Image | None:
    image_b64 = _get_value(payload, "bytes")
    image_format = _get_value(payload, "format")

    if not isinstance(image_b64, str) or not image_b64.strip():
        return None

    mime_type = _mime_type_from_format(image_format)
    return Image(content=_decode_base64(image_b64), mime_type=mime_type)


def _mime_type_from_format(image_format: object) -> str:
    if not isinstance(image_format, str) or not image_format.strip():
        return "image/jpeg"

    normalized = image_format.strip().lower()
    if normalized == "jpg":
        normalized = "jpeg"
    return f"image/{normalized}"


def _decode_base64(value: str) -> bytes:
    try:
        return base64.b64decode(value)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Invalid base64 image payload") from exc


def _get_value(payload: object, key: str) -> object:
    if isinstance(payload, dict):
        return payload.get(key)
    return getattr(payload, key, None)
