"""Logic used by the AG-UI router.

The implementation is split by concern:

- ``messages`` — AG-UI messages → Agno messages
- ``chunks`` — the event buffer and the text content of an Agno chunk
- ``events`` — the AG-UI events built from an Agno response stream

This module is the façade the rest of the service imports. It re-exports
the entry points, so
``from courtpay_agents.agent.agui.utils import convert_agui_messages_to_agno_messages``
keeps working.
"""
from courtpay_agents.agent.agui.chunks import (  # noqa: F401
    EventBuffer,
    _NOT_FOUND,
    _collect_team_member_contents,
    _is_assistant_message_with_content,
    _latest_assistant_message_text,
    _member_response_content,
    extract_response_chunk_content,
    extract_team_response_chunk_content,
)
from courtpay_agents.agent.agui.events import (  # noqa: F401
    _StreamState,
    _build_text_events,
    _build_tool_call_completed_events,
    _build_tool_call_start_events,
    _create_completion_events,
    _create_events_from_chunk,
    _emit_event_logic,
    _emit_events,
    _end_active_tool_calls,
    _extract_chunk_content,
    _frontend_tool_call_events,
    _frontend_tool_call_events_for_tool,
    _is_completion_chunk,
    _is_tool_call_completed,
    _is_tool_call_started,
    _reasoning_events_for_chunk,
    _stream_chunk_events,
    _stream_completion_events,
    _stream_regular_chunks,
    _tool_call_parent_id,
    async_stream_agno_response_as_agui_events,
)
from courtpay_agents.agent.agui.messages import (  # noqa: F401
    _agno_assistant_message,
    _agno_message_from_agui,
    _agno_tool_message,
    _agno_user_message,
    _answered_tool_call_ids,
    _answered_tool_calls,
    _decode_base64,
    _extract_user_content_and_images,
    _get_value,
    _image_from_content_part,
    _image_from_data_source,
    _image_from_legacy_payload,
    _image_from_source,
    _image_from_url_source,
    _image_parts_from_content_list,
    _is_usable_image_value,
    _legacy_image_for_message,
    _mime_type_from_format,
    _sanitize_tool_call_messages,
    _source_mime_type,
    _strip_orphaned_tool_calls,
    _text_from_content_part,
    _text_from_string_content,
    _text_parts_from_content_list,
    convert_agui_messages_to_agno_messages,
)
