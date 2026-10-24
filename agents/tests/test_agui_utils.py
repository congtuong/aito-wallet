"""Tests for AGUI -> Agno message conversion utilities."""

import base64

from ag_ui.core import RunAgentInput

from courtpay_agents.agent.agui.utils import convert_agui_messages_to_agno_messages


def _make_run_input(messages: list[dict]) -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-1",
            "runId": "run-1",
            "state": {"tenant_id": "tenant-1"},
            "messages": messages,
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


def test_convert_agui_user_message_with_data_image_part() -> None:
    image_bytes = b"receipt-image"
    image_b64 = base64.b64encode(image_bytes).decode("ascii")
    run_input = _make_run_input(
        [
            {
                "id": "m1",
                "role": "user",
                "content": [
                    {"type": "text", "text": "Doc hoa don nay"},
                    {
                        "type": "image",
                        "source": {
                            "type": "data",
                            "value": image_b64,
                            "mimeType": "image/png",
                        },
                    },
                ],
            }
        ]
    )

    converted = convert_agui_messages_to_agno_messages(run_input.messages)

    assert len(converted) == 1
    assert converted[0].role == "user"
    assert converted[0].content == "Doc hoa don nay"
    assert converted[0].images is not None
    assert len(converted[0].images) == 1
    assert converted[0].images[0].mime_type == "image/png"
    assert converted[0].images[0].content == image_bytes


def test_convert_agui_user_message_with_url_image_part() -> None:
    run_input = _make_run_input(
        [
            {
                "id": "m1",
                "role": "user",
                "content": [
                    {"type": "text", "text": "Phan tich hinh"},
                    {
                        "type": "image",
                        "source": {
                            "type": "url",
                            "value": "https://example.com/receipt.jpg",
                            "mimeType": "image/jpeg",
                        },
                    },
                ],
            }
        ]
    )

    converted = convert_agui_messages_to_agno_messages(run_input.messages)

    assert converted[0].content == "Phan tich hinh"
    assert converted[0].images is not None
    assert converted[0].images[0].url == "https://example.com/receipt.jpg"
    assert converted[0].images[0].mime_type == "image/jpeg"


def test_convert_agui_user_message_with_legacy_image_field() -> None:
    image_bytes = b"legacy-image"
    image_b64 = base64.b64encode(image_bytes).decode("ascii")
    run_input = _make_run_input(
        [
            {
                "id": "m1",
                "role": "user",
                "content": "",
                "image": {
                    "format": "png",
                    "bytes": image_b64,
                },
            }
        ]
    )

    converted = convert_agui_messages_to_agno_messages(run_input.messages)

    assert converted[0].images is not None
    assert converted[0].images[0].mime_type == "image/png"
    assert converted[0].images[0].content == image_bytes
