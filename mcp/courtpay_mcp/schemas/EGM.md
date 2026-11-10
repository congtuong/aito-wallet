# Schemas

## Overview

Pydantic request models for the MCP event tools. The MCP server runs on its own
dependency surface and shares no code with `backend/`, so the shapes consumed by
the backend event service are mirrored here rather than imported. Field surface
matches `backend/app/schemas/event.py` and the event conversion service.

## Interface

- `EventCreate` — validated payload for creating an event: `title` (1–200 chars), optional `description`, `start_time`, `end_time`, `location`.
- `EventSplitType` — `Literal["equal", "custom", "percentage", "host_pays_all"]`; the accepted split strategies for event conversion.
- `EventConvertRequest` — validated payload for converting a closed event into a `CashOut`: `paid_by_member_id`, optional `title`, `category` (`booking` | `ministop` | `coaching` | `equipment` | `other`), `total_amount` (`> 0`), `split_type`, `line_item_description`, `custom_amounts`, `percentages`, `notes`.

## Invariants

- `EventCreate.title` must be between 1 and 200 characters. The tool layer enforces the rule first, and more strictly: `event_tools.create_event` raises `ValueError("title must be 1-200 characters.")` for a blank or whitespace-only title and for a title longer than 200 characters before it ever constructs an `EventCreate`, so the schema's `min_length=1`/`max_length=200` is the second line of defence rather than the first.
- `EventConvertRequest.total_amount` must be strictly greater than zero; amounts are integer VND.
- `EventConvertRequest.category` is restricted to the five fixed expense categories.
- `EventSplitType` is the single source of truth for the split strategies the event domain accepts; `host_pays_all` is event-only and is not accepted by the generic expense domain.
- Datetime fields are exchanged as ISO-8601 strings, not `datetime` objects, so the MCP schema stays transport-agnostic.

## Side Effects

- None. These are pure validation models; constructing one performs no I/O and touches no database.

## Verification

- Run: `cd mcp && uv run pytest`
