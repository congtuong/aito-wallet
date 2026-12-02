"""A photo must reach the model on its own turn only.

The factory keeps six runs of history and Agno persists media in the session
by default. A stored picture is deep-copied back into every later model call,
so the receipt of turn one was re-sent - and re-billed - on every turn of the
chat. This pins the model input of the second turn, not just the request body.
"""

import uuid
from copy import deepcopy
from unittest.mock import patch

import pytest
import pytest_asyncio
from agno.db.sqlite import AsyncSqliteDb
from agno.media import Image
from agno.models.base import Model
from agno.models.message import Message
from agno.models.response import ModelResponse

from courtpay_agents.agent.factory import create_agent


@pytest_asyncio.fixture
async def byok_user(db_session, user_id):
    """A user with one encrypted Gemini key — the BYOK precondition."""
    from courtpay_agents.crypto import encrypt_key
    from courtpay_agents.models.user_api_key import UserApiKey

    db_session.add(UserApiKey(user_id=user_id, provider="gemini", encrypted_key=encrypt_key("test-gemini-key")))
    await db_session.flush()
    return user_id

PNG_BYTES = b"\x89PNG\r\n\x1a\nreceipt"


class RecordingModel(Model):
    """A model that records the messages each run hands it."""

    def __init__(self):
        super().__init__(id="recording-model", name="recording-model")
        self.calls: list[list[Message]] = []

    def _record(self, messages):
        self.calls.append(deepcopy(messages or []))
        return ModelResponse(role="assistant", content="ok")

    def invoke(self, messages=None, assistant_message=None, **kwargs):
        return self._record(messages)

    async def ainvoke(self, messages=None, assistant_message=None, **kwargs):
        return self._record(messages)

    def invoke_stream(self, messages=None, assistant_message=None, **kwargs):
        yield self._record(messages)

    async def ainvoke_stream(self, messages=None, assistant_message=None, **kwargs):
        yield self._record(messages)

    def _parse_provider_response(self, response, **kwargs):
        return ModelResponse(role="assistant", content="ok")

    def _parse_provider_response_delta(self, response):
        return ModelResponse(role="assistant", content="ok")


def _images_in(messages):
    """(role, image count, image bytes) for the messages carrying media."""
    return [
        (msg.role, len(msg.images or []), sum(len(image.content or b"") for image in msg.images or []))
        for msg in messages
        if msg.images
    ]


@pytest.mark.asyncio
async def test_a_photo_is_not_replayed_from_history(
    db_session, mock_mcp_tools, tenant_id, member_id, byok_user, tmp_path
):
    """The second turn's model input carries text history, not pixels."""
    recorder = RecordingModel()
    agno_db = AsyncSqliteDb(db_file=str(tmp_path / "agno.db"))

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=recorder), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools), \
         patch("courtpay_agents.agent.factory.get_agno_db", return_value=agno_db):

        agent = await create_agent(
            session_id=str(uuid.uuid4()),
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user),
            post_hooks=[],
        )

        await agent.arun(
            input=[Message(role="user", content="doc hoa don", images=[Image(content=PNG_BYTES, mime_type="image/png")])]
        )
        await agent.arun(input=[Message(role="user", content="chia deu cho Alice va Bob")])

    assert len(recorder.calls) == 2
    # The picture is the point of its own turn.
    assert _images_in(recorder.calls[0]) == [("user", 1, len(PNG_BYTES))]
    # ... and it must not come back from the session on the next one.
    assert _images_in(recorder.calls[1]) == []
    # The text of the earlier turn is still there.
    assert [msg.content for msg in recorder.calls[1] if msg.role == "user"] == [
        "doc hoa don",
        "chia deu cho Alice va Bob",
    ]
