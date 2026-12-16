"""Async router handling exposing an Agno Agent or Team in an AG-UI compatible format for B4B internal."""

import logging
import uuid
from typing import AsyncIterator, List, Callable

from ag_ui.core import (
    BaseEvent,
    EventType,
    RunAgentInput,
    RunErrorEvent,
    RunStartedEvent,
)
from ag_ui.core.types import Message as AGUIMessage, Context
from ag_ui.encoder import EventEncoder
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from agno.agent.agent import Agent
from courtpay_agents.agent.execution.loop import prepare_agent_run
from courtpay_agents.agent.grounding import exposed_tool_names
from .utils import (
    async_stream_agno_response_as_agui_events,
    convert_agui_messages_to_agno_messages,
)
from .auth import require_auth, AuthUser

logger = logging.getLogger(__name__)


def _filter_context_items(context: List[Context]) -> List[Context]:
    """Drop context items that contain conversation_history to avoid duplication.

    These contexts (like page_data with currentTicket.conversation_history) already
    have messages represented in the messages array.
    """
    filtered_context = []
    for ctx in context:
        # Skip context items that contain conversation_history data
        if ctx.value and "conversation_history" in ctx.value:
            logger.debug(f"Skipping context '{ctx.description}' containing conversation_history")
            continue
        filtered_context.append(ctx)
    return filtered_context


def _append_context_to_last_user_message(
    messages: List[AGUIMessage], context_str: str
) -> List[AGUIMessage]:
    """Copy of `messages` with the context appended to the last user message."""
    # Create a copy of messages to avoid mutating the original
    result_messages = []
    context_appended = False

    # Find the last user message and append context to it
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].role == "user" and not context_appended:
            # Create a new message with appended context. A multi-part turn
            # (text + image) keeps its parts: replacing the list with its
            # repr dropped the image before the model ever saw it.
            content = messages[i].content
            if isinstance(content, list):
                updated_message = messages[i].model_copy(
                    update={
                        "content": [*content, {"type": "text", "text": f"Context:\n{context_str}"}]
                    }
                )
            else:
                updated_message = messages[i].model_copy(
                    update={"content": f"{content}\n\nContext:\n{context_str}"}
                )
            result_messages.append(updated_message)
            context_appended = True
        else:
            result_messages.append(messages[i])

    # Reverse back to original order since we iterated backwards
    return list(reversed(result_messages))


def append_context_to_messages(
    messages: List[AGUIMessage], context: List[Context]
) -> List[AGUIMessage]:
    """Append context to the final user message if context exists and messages are present.

    Note: Filters out context items that contain conversation_history to avoid
    duplicating messages that are already in the messages array.
    """
    if not context or not messages:
        return messages

    filtered_context = _filter_context_items(context)

    if not filtered_context:
        return messages

    # Format context items into a readable string
    context_str = "\n".join(f"• {ctx.description}: {ctx.value}" for ctx in filtered_context)

    return _append_context_to_last_user_message(messages, context_str)


async def run_agent(agent: Agent, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
    """Run the contextual Agent, mapping AG-UI input messages to Agno format, and streaming the response in AG-UI format."""
    run_id = run_input.run_id or str(uuid.uuid4())

    try:
        prepared_run = await prepare_agent_run(agent, run_input)

        # Preparing the input for the Agent and emitting the run started event
        messages = prepared_run.messages
        messages = append_context_to_messages(messages, run_input.context)
        messages = convert_agui_messages_to_agno_messages(messages)
        yield RunStartedEvent(
            type=EventType.RUN_STARTED, thread_id=run_input.thread_id, run_id=run_id
        )
        # Request streaming response from agent
        # Note: Uses agent.session_id (set by factory via get_or_create_session)
        # for stable session affinity, NOT the ephemeral thread_id from CopilotKit.
        response_stream = agent.arun(
            input=messages,
            session_state=prepared_run.session_state,
            stream=True,
            stream_events=True,
        )

        # Stream the response content in AG-UI format
        async for event in async_stream_agno_response_as_agui_events(
            response_stream=response_stream,  # type: ignore
            thread_id=run_input.thread_id,
            run_id=run_id,
            route_tools=exposed_tool_names(agent),
        ):
            yield event

    # Emit a RunErrorEvent if any error occurs
    except Exception as e:
        logger.error(f"Error running agent: {e}", exc_info=True)
        yield RunErrorEvent(type=EventType.RUN_ERROR, message=str(e))


def attach_routes(
    router: APIRouter,
    agent_factory: Callable,
) -> APIRouter:
    """Attach routes for B4B internal agent with authentication."""

    encoder = EventEncoder()

    @router.post("/agui")
    async def run_b4b_agent(
        run_input: RunAgentInput,
        request: Request,
        current_user: AuthUser = Depends(require_auth),
    ):
        """Run B4B internal agent with authenticated user context and JWT token."""

        async def event_generator():
            try:
                # Create agent with user context and JWT token
                agent_instance = await agent_factory(current_user, request, run_input)

                # Run the agent
                async for event in run_agent(agent_instance, run_input):
                    encoded_event = encoder.encode(event)
                    yield encoded_event

            except Exception as e:
                logger.error(f"Error running B4B internal agent: {e}", exc_info=True)
                error_event = RunErrorEvent(
                    type=EventType.RUN_ERROR, message=f"Agent error: {str(e)}"
                )
                encoded_event = encoder.encode(error_event)
                yield encoded_event

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
                "Access-Control-Allow-Headers": "*",
            },
        )

    @router.get("/status")
    async def get_status():
        return {"status": "available"}

    return router
