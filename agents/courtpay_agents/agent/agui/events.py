"""The AG-UI events built from an Agno response stream.

The event buffer tracks the tool calls and text messages that are still
open, so the events of one response stream come out in the order the AG-UI
protocol expects: the text message and the tool calls of one run come out
in order, and the completion chunk only produces the cleanup events.
"""
import json
import uuid
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, List, Tuple, Union

from ag_ui.core import (
    BaseEvent,
    EventType,
    RunFinishedEvent,
    StepFinishedEvent,
    StepStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)

from agno.run.agent import RunEvent, RunOutputEvent, RunPausedEvent
from agno.run.team import TeamRunEvent, TeamRunOutputEvent

from courtpay_agents.agent.agui.chunks import (
    EventBuffer,
    extract_response_chunk_content,
    extract_team_response_chunk_content,
)
from courtpay_agents.agent.grounding import apply_grounding


def _extract_chunk_content(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
) -> str | None:
    """Extract the text content carried by a chunk, if it is a content event."""
    if chunk.event == RunEvent.run_content:
        return extract_response_chunk_content(chunk)  # type: ignore
    if chunk.event == TeamRunEvent.run_content:
        return extract_team_response_chunk_content(chunk)  # type: ignore
    return None


def _build_text_events(
    content: str | None,
    message_id: str,
    message_started: bool,
    event_buffer: EventBuffer,
) -> Tuple[List[BaseEvent], bool, str]:
    """Build the text-message events for a chunk carrying text content."""
    events_to_emit: List[BaseEvent] = []

    # Handle the message start event, emitted once per message
    if not message_started:
        message_started = True
        message_id = event_buffer.start_text_message()

        # Clear pending tool calls parent ID when starting new text message
        event_buffer.clear_pending_tool_calls_parent_id()

        start_event = TextMessageStartEvent(
            type=EventType.TEXT_MESSAGE_START,
            message_id=message_id,
            role="assistant",
        )
        events_to_emit.append(start_event)

    # Handle the text content event, emitted once per text chunk
    if content is not None and content != "":
        content_event = TextMessageContentEvent(
            type=EventType.TEXT_MESSAGE_CONTENT,
            message_id=message_id,
            delta=content,
        )
        events_to_emit.append(content_event)  # type: ignore

    return events_to_emit, message_started, message_id


def _build_tool_call_start_events(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    message_id: str,
    message_started: bool,
    event_buffer: EventBuffer,
) -> Tuple[List[BaseEvent], bool, str]:
    """Build the events for a chunk that starts a new tool call."""
    events_to_emit: List[BaseEvent] = []

    if chunk.tool is not None:  # type: ignore
        tool_call = chunk.tool  # type: ignore

        # End current text message and handle for tool calls
        current_message_id = message_id
        if message_started:
            # End the current text message
            end_message_event = TextMessageEndEvent(
                type=EventType.TEXT_MESSAGE_END, message_id=current_message_id
            )
            events_to_emit.append(end_message_event)

            # Set this message as the parent for any upcoming tool calls
            # This ensures multiple sequential tool calls all use the same parent
            event_buffer.set_pending_tool_calls_parent_id(current_message_id)

            # Reset message started state and generate new message_id for future messages
            message_started = False
            message_id = str(uuid.uuid4())

        # Get the parent message ID - this will use pending parent if set, ensuring multiple tool calls in sequence have the same parent
        parent_message_id = event_buffer.get_parent_message_id_for_tool_call()

        if not parent_message_id:
            parent_message_id = current_message_id

        start_event = ToolCallStartEvent(
            type=EventType.TOOL_CALL_START,
            tool_call_id=tool_call.tool_call_id,  # type: ignore
            tool_call_name=tool_call.tool_name,  # type: ignore
            parent_message_id=parent_message_id,
        )
        events_to_emit.append(start_event)

        args_event = ToolCallArgsEvent(
            type=EventType.TOOL_CALL_ARGS,
            tool_call_id=tool_call.tool_call_id,  # type: ignore
            delta=json.dumps(tool_call.tool_args),
        )
        events_to_emit.append(args_event)  # type: ignore

    return events_to_emit, message_started, message_id


def _build_tool_call_completed_events(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    event_buffer: EventBuffer,
) -> List[BaseEvent]:
    """Build the events for a chunk that completes a tool call."""
    events_to_emit: List[BaseEvent] = []

    if chunk.tool is not None:  # type: ignore
        tool_call = chunk.tool  # type: ignore
        if tool_call.tool_call_id not in event_buffer.ended_tool_call_ids:
            end_event = ToolCallEndEvent(
                type=EventType.TOOL_CALL_END,
                tool_call_id=tool_call.tool_call_id,  # type: ignore
            )
            events_to_emit.append(end_event)

            if tool_call.result is not None:
                # Wrap the result to include tool name metadata
                # This allows the frontend to extract the tool name since
                # ToolCallResultEvent doesn't have a tool_call_name field
                wrapped_result = json.dumps({
                    "__tool_name__": tool_call.tool_name,
                    "__tool_call_id__": tool_call.tool_call_id,
                    "result": tool_call.result
                })
                result_event = ToolCallResultEvent(
                    type=EventType.TOOL_CALL_RESULT,
                    tool_call_id=tool_call.tool_call_id,  # type: ignore
                    content=wrapped_result,
                    role="tool",
                    message_id=str(uuid.uuid4()),
                )
                events_to_emit.append(result_event)

    return events_to_emit


def _is_tool_call_started(chunk: Union[RunOutputEvent, TeamRunOutputEvent]) -> bool:
    """True for the chunk that starts a tool call."""
    return (
        chunk.event == RunEvent.tool_call_started
        or chunk.event == TeamRunEvent.tool_call_started
    )


def _is_tool_call_completed(chunk: Union[RunOutputEvent, TeamRunOutputEvent]) -> bool:
    """True for the chunk that completes a tool call."""
    return (
        chunk.event == RunEvent.tool_call_completed
        or chunk.event == TeamRunEvent.tool_call_completed
    )


def _reasoning_events_for_chunk(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
) -> List[BaseEvent]:
    """The step events for a reasoning chunk."""
    if chunk.event == RunEvent.reasoning_started:
        return [
            StepStartedEvent(
                type=EventType.STEP_STARTED, step_name="reasoning"
            )
        ]
    if chunk.event == RunEvent.reasoning_completed:
        return [
            StepFinishedEvent(
                type=EventType.STEP_FINISHED, step_name="reasoning"
            )
        ]
    return []


def _create_events_from_chunk(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    message_id: str,
    message_started: bool,
    event_buffer: EventBuffer,
) -> Tuple[List[BaseEvent], bool, str]:
    """
    Process a single chunk and return events to emit + updated message_started state.

    Args:
        chunk: The event chunk to process
        message_id: Current message identifier
        message_started: Whether a message is currently active
        event_buffer: Event buffer for tracking tool call state

    Returns:
        Tuple of (events_to_emit, new_message_started_state, message_id)
    """
    events_to_emit: List[BaseEvent] = []

    # Extract content if the contextual event is a content event
    content = _extract_chunk_content(chunk)

    # Handle text responses
    if content is not None:
        text_events, message_started, message_id = _build_text_events(
            content, message_id, message_started, event_buffer
        )
        events_to_emit.extend(text_events)

    # Handle starting a new tool
    elif _is_tool_call_started(chunk):
        tool_events, message_started, message_id = _build_tool_call_start_events(
            chunk, message_id, message_started, event_buffer
        )
        events_to_emit.extend(tool_events)

    # Handle tool call completion
    elif _is_tool_call_completed(chunk):
        events_to_emit.extend(
            _build_tool_call_completed_events(chunk, event_buffer)
        )

    # Handle reasoning
    else:
        events_to_emit.extend(_reasoning_events_for_chunk(chunk))

    return events_to_emit, message_started, message_id


def _end_active_tool_calls(event_buffer: EventBuffer) -> List[BaseEvent]:
    """Close the tool calls that are still active."""
    events_to_emit: List[BaseEvent] = []
    for tool_call_id in list(event_buffer.active_tool_call_ids):
        if tool_call_id not in event_buffer.ended_tool_call_ids:
            end_event = ToolCallEndEvent(
                type=EventType.TOOL_CALL_END,
                tool_call_id=tool_call_id,
            )
            events_to_emit.append(end_event)
    return events_to_emit


def _tool_call_parent_id(event_buffer: EventBuffer, message_id: str) -> str:
    """The parent message id for a frontend tool call."""
    parent_message_id = event_buffer.get_parent_message_id_for_tool_call()
    if not parent_message_id:
        parent_message_id = message_id  # Fallback to the passed message_id
    return parent_message_id


def _frontend_tool_call_events_for_tool(
    tool: Any,
    event_buffer: EventBuffer,
    message_id: str,
) -> List[BaseEvent]:
    """The start/args/end events of one frontend tool call."""
    if tool.tool_call_id is None or tool.tool_name is None:
        return []

    parent_message_id = _tool_call_parent_id(event_buffer, message_id)

    start_event = ToolCallStartEvent(
        type=EventType.TOOL_CALL_START,
        tool_call_id=tool.tool_call_id,
        tool_call_name=tool.tool_name,
        parent_message_id=parent_message_id,
    )

    args_event = ToolCallArgsEvent(
        type=EventType.TOOL_CALL_ARGS,
        tool_call_id=tool.tool_call_id,
        delta=json.dumps(tool.tool_args),
    )

    end_event = ToolCallEndEvent(
        type=EventType.TOOL_CALL_END,
        tool_call_id=tool.tool_call_id,
    )

    return [start_event, args_event, end_event]


def _frontend_tool_call_events(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    event_buffer: EventBuffer,
    message_id: str,
) -> List[BaseEvent]:
    """The events for the frontend tool calls of a paused run."""
    events_to_emit: List[BaseEvent] = []
    # emit frontend tool calls, i.e. external_execution=True
    if isinstance(chunk, RunPausedEvent) and chunk.tools is not None:
        for tool in chunk.tools:
            events_to_emit.extend(
                _frontend_tool_call_events_for_tool(tool, event_buffer, message_id)
            )
    return events_to_emit


def _create_completion_events(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    event_buffer: EventBuffer,
    message_started: bool,
    message_id: str,
    thread_id: str,
    run_id: str,
) -> List[BaseEvent]:
    """Create events for run completion."""
    events_to_emit: List[BaseEvent] = []

    # End remaining active tool calls if needed
    events_to_emit.extend(_end_active_tool_calls(event_buffer))

    # End the message and run, denoting the end of the session
    if message_started:
        end_message_event = TextMessageEndEvent(
            type=EventType.TEXT_MESSAGE_END, message_id=message_id
        )
        events_to_emit.append(end_message_event)

    events_to_emit.extend(_frontend_tool_call_events(chunk, event_buffer, message_id))

    run_finished_event = RunFinishedEvent(
        type=EventType.RUN_FINISHED, thread_id=thread_id, run_id=run_id
    )
    events_to_emit.append(run_finished_event)

    return events_to_emit


def _emit_event_logic(event: BaseEvent, event_buffer: EventBuffer) -> List[BaseEvent]:
    """Process an event and return events to actually emit."""
    events_to_emit: List[BaseEvent] = [event]

    # Update the event buffer state for tracking purposes
    if event.type == EventType.TOOL_CALL_START:
        tool_call_id = getattr(event, "tool_call_id", None)
        if tool_call_id:
            event_buffer.start_tool_call(tool_call_id)
    elif event.type == EventType.TOOL_CALL_END:
        tool_call_id = getattr(event, "tool_call_id", None)
        if tool_call_id:
            event_buffer.end_tool_call(tool_call_id)

    return events_to_emit


def _is_completion_chunk(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
) -> bool:
    """True for the chunk that ends (or pauses) the run."""
    return (
        chunk.event == RunEvent.run_completed
        or chunk.event == TeamRunEvent.run_completed
        or chunk.event == RunEvent.run_paused
    )


async def _emit_events(
    events: List[BaseEvent],
    event_buffer: EventBuffer,
) -> AsyncIterator[BaseEvent]:
    """Run the emit logic for every event and yield the results."""
    for event in events:
        events_to_emit = _emit_event_logic(event_buffer=event_buffer, event=event)
        for emit_event in events_to_emit:
            yield emit_event


@dataclass
class _StreamState:
    """Mutable state carried across the chunks of one response stream."""

    message_id: str = ""
    message_started: bool = False
    completion_chunk: Union[RunOutputEvent, TeamRunOutputEvent] | None = None
    stream_completed: bool = False
    buffered_text_events: List[BaseEvent] = field(default_factory=list)
    executed_tool_names: List[str] = field(default_factory=list)


async def _stream_chunk_events(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    state: _StreamState,
    event_buffer: EventBuffer,
) -> AsyncIterator[BaseEvent]:
    """Yield the AG-UI events of a regular (non-completion) chunk."""
    events_from_chunk, state.message_started, state.message_id = _create_events_from_chunk(
        chunk, state.message_id, state.message_started, event_buffer
    )

    async for emit_event in _emit_events(events_from_chunk, event_buffer):
        yield emit_event


async def _stream_completion_events(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    event_buffer: EventBuffer,
    state: _StreamState,
    thread_id: str,
    run_id: str,
) -> AsyncIterator[BaseEvent]:
    """Yield the AG-UI cleanup events of the completion chunk."""
    completion_events = _create_completion_events(
        chunk,
        event_buffer,
        state.message_started,
        state.message_id,
        thread_id,
        run_id,
    )
    async for emit_event in _emit_events(completion_events, event_buffer):
        yield emit_event


_TEXT_EVENT_TYPES = frozenset(
    {
        EventType.TEXT_MESSAGE_START,
        EventType.TEXT_MESSAGE_CONTENT,
        EventType.TEXT_MESSAGE_END,
    }
)


def _record_tool_name(
    chunk: Union[RunOutputEvent, TeamRunOutputEvent],
    state: _StreamState,
) -> None:
    """Remember the tools executed so grounding knows the turn used data."""
    if not (_is_tool_call_started(chunk) or _is_tool_call_completed(chunk)):
        return
    tool = getattr(chunk, "tool", None)
    name = getattr(tool, "tool_name", None)
    if isinstance(name, str) and name and name not in state.executed_tool_names:
        state.executed_tool_names.append(name)


async def _stream_regular_chunks(
    response_stream: AsyncIterator[Union[RunOutputEvent, TeamRunOutputEvent]],
    state: _StreamState,
    event_buffer: EventBuffer,
    route_tools: tuple[str, ...],
) -> AsyncIterator[BaseEvent]:
    """Yield tool/step events; buffer text events until grounding is decided."""
    async for chunk in response_stream:
        # Check if this is a completion event
        if _is_completion_chunk(chunk):
            # Store completion chunk but don't process it yet
            state.completion_chunk = chunk
            state.stream_completed = True
        else:
            _record_tool_name(chunk, state)
            # Buffer text events so an ungrounded final answer can be replaced
            # before anything reaches the client. A tool event must come after
            # the text that preceded it, so flush buffered text first.
            events_from_chunk: List[BaseEvent] = []
            async for emit_event in _stream_chunk_events(chunk, state, event_buffer):
                events_from_chunk.append(emit_event)
            for emit_event in events_from_chunk:
                if emit_event.type in _TEXT_EVENT_TYPES:
                    state.buffered_text_events.append(emit_event)
                else:
                    if state.buffered_text_events and state.executed_tool_names:
                        for flushed in _flush_buffered_text(state, route_tools):
                            yield flushed
                        state.buffered_text_events.clear()
                    yield emit_event


def _flush_buffered_text(
    state: _StreamState,
    route_tools: tuple[str, ...],
) -> List[BaseEvent]:
    """Return the text events after enforcing the grounding rule."""
    raw_text = "".join(
        getattr(event, "delta", "")
        for event in state.buffered_text_events
        if event.type == EventType.TEXT_MESSAGE_CONTENT
    )
    grounded_text = apply_grounding(
        raw_text, state.executed_tool_names, route_tools
    )
    if grounded_text == raw_text:
        return list(state.buffered_text_events)

    # The streamed text was an ungrounded claim: replace it with one complete
    # grounded message. No message remains open for completion cleanup.
    state.message_started = False
    if not grounded_text:
        return []
    message_id = str(uuid.uuid4())
    return [
        TextMessageStartEvent(
            type=EventType.TEXT_MESSAGE_START,
            message_id=message_id,
            role="assistant",
        ),
        TextMessageContentEvent(
            type=EventType.TEXT_MESSAGE_CONTENT,
            message_id=message_id,
            delta=grounded_text,
        ),
        TextMessageEndEvent(
            type=EventType.TEXT_MESSAGE_END,
            message_id=message_id,
        ),
    ]


# Async version - thin wrapper
async def async_stream_agno_response_as_agui_events(
    response_stream: AsyncIterator[Union[RunOutputEvent, TeamRunOutputEvent]],
    thread_id: str,
    run_id: str,
    route_tools: tuple[str, ...] = (),
) -> AsyncIterator[BaseEvent]:
    """Map the Agno response stream to AG-UI format, handling event ordering constraints."""
    state = _StreamState()
    event_buffer = EventBuffer()

    async for emit_event in _stream_regular_chunks(
        response_stream, state, event_buffer, route_tools
    ):
        yield emit_event

    for emit_event in _flush_buffered_text(state, route_tools):
        yield emit_event

    # Process ONLY completion cleanup events, not content from completion chunk
    final_chunk = state.completion_chunk
    # Ensure completion events are always emitted even when stream ends naturally
    if not state.stream_completed:
        # Create a synthetic completion event to ensure proper cleanup
        from agno.run.agent import RunCompletedEvent

        final_chunk = RunCompletedEvent()

    if final_chunk:
        async for emit_event in _stream_completion_events(
            final_chunk, event_buffer, state, thread_id, run_id
        ):
            yield emit_event
