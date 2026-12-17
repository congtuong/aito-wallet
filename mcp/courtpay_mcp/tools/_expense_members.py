"""Translate named MCP participants and split keys to backend member IDs."""

from collections.abc import Iterator
from itertools import chain

from courtpay_mcp import backend
from courtpay_mcp.tools._member_resolver import resolve_member


class MissingMembers(ValueError):
    def __init__(self, names: list[str]) -> None:
        self.names = names
        super().__init__("; ".join(f"Unknown member: {name}" for name in names))


def _identifiers(lines: list[dict]) -> Iterator[str]:
    for line in lines:
        participants = line["participant_names"]
        if not isinstance(participants, list) or not participants:
            raise ValueError("Each line must have a list of participant names or IDs.")
        if not all(isinstance(name, str) and name.strip() for name in participants):
            raise ValueError("Participant names or IDs must be non-empty strings.")
        yield from participants
        for key in ("custom_splits", "participant_slots"):
            values = line[key]
            if values is not None:
                if not isinstance(values, dict):
                    raise ValueError(f"{key} must map participant names to integers.")
                yield from values


async def resolve_draft_members(
    tenant_id: str,
    requester_member_id: str,
    created_by_name: str,
    paid_by_name: str,
    lines: list[dict],
) -> tuple[dict[str, str], dict[str, str]]:
    """Resolve each distinct identifier once, retaining all missing names for a dry run."""
    ids: dict[str, str] = {}
    names: dict[str, str] = {}
    missing = []
    identifiers = chain((created_by_name, paid_by_name), _identifiers(lines))
    for identifier in dict.fromkeys(identifiers):
        try:
            member = await resolve_member(tenant_id, identifier, member_id=requester_member_id)
        except backend.BackendError as exc:
            if exc.status_code != 404:
                raise
            missing.append(identifier)
            continue
        member_id = member["id"]
        # The API always creates as the authenticated actor. Never substitute a
        # caller-supplied creator into the service authentication headers.
        if identifier == created_by_name and member_id != requester_member_id:
            raise ValueError("created_by_name must match the authenticated member.")
        ids[identifier] = member_id
        names[member_id] = member["name"]
    if missing:
        raise MissingMembers(missing)
    return ids, names


def _by_id(values: dict, ids: dict[str, str]) -> dict:
    result = {ids[key]: value for key, value in values.items()}
    if len(result) != len(values):
        raise ValueError("Split configuration lists the same member more than once.")
    return result


def line_payload(line: dict, ids: dict[str, str]) -> dict:
    participants = [ids[name] for name in line["participant_names"]]
    if len(set(participants)) != len(participants):
        raise ValueError(
            f"Participant listed more than once in '{line['description']}'. "
            "List each person once and use participant_slots or a custom split."
        )
    payload = {
        "description": line["description"],
        "quantity": line["quantity"],
        "unit_price": line["unit_price"],
        "discount_amount": line["discount_amount"],
        "participant_ids": participants,
        "split_type": line["split_type"],
    }
    if line["custom_splits"]:
        if line["split_type"] == "equal":
            raise ValueError("Equal split does not accept custom_splits.")
        key = "percentages" if line["split_type"] == "percentage" else "custom_amounts"
        payload[key] = _by_id(line["custom_splits"], ids)
    if line["participant_slots"] is not None:
        payload["participant_slots"] = _by_id(line["participant_slots"], ids)
    return payload
