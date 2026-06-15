"""End-to-end learning loop test: 10 simulated user runs.

Verifies UserSkillProfile evolves as the agent does work:
  - counters bump on successful create_expense / create_multi_line_expense
  - top-N sorting by count desc
  - cap at 20 entries
  - profile block injected into agent instructions reflects learning
  - per-user isolation across runs

Prints the compact prompt at each step so you can see the agent's view.
"""
import uuid
from pathlib import Path
from typing import Any

import pytest

from cortexmem.profile_store import (
    CounterEntry,
    FileUserProfileStore,
    UserSkillProfile,
)
from app.agent.execution.reflection import _write_back_profile
from app.agent.execution.loop import _apply_memory_instruction, _inject_memory_context


def _user_id() -> str:
    return str(uuid.uuid4())


class _FakeAgent:
    def __init__(self, user_id: str, profile_store: FileUserProfileStore):
        self.session_state = {
            "tenant_id": str(uuid.uuid4()),
            "member_id": str(uuid.uuid4()),
            "user_id": user_id,
        }
        self.context = {"profile_store": profile_store, "memory_manager": None, "user_id": user_id}
        self.instructions = ["BASE"]
        self._base_instructions = ["BASE"]


async def _simulate_run(
    agent: _FakeAgent,
    *,
    tool: str,
    paid_by: str,
    participants: list[str],
    category: str,
    success: bool = True,
) -> None:
    """Simulate one agent run: build a tool_summary and write back."""
    tool_summary = [
        {
            "name": tool,
            "args": {
                "paid_by_name": paid_by,
                "category": category,
                "participant_names": participants,
            },
            "success": success,
        }
    ]
    await _write_back_profile(agent, tool_summary)


@pytest.mark.asyncio
async def test_learning_loop_10_runs_prints_evolution(tmp_path: Path, capsys):
    """10 simulated cash-out runs against the same user, with a side user
    to confirm isolation. Prints the profile after each run."""
    user_a = _user_id()
    user_b = _user_id()

    store_a = FileUserProfileStore(tmp_path)
    store_b = FileUserProfileStore(tmp_path)
    agent_a = _FakeAgent(user_a, store_a)
    agent_b = _FakeAgent(user_b, store_b)

    runs = [
        # (tool, paid_by, participants, category)
        ("create_expense", "Alice", ["Bob", "Charlie"], "booking"),
        ("create_expense", "Alice", ["Bob", "Charlie"], "booking"),
        ("create_expense", "Bob", ["Alice", "Charlie"], "booking"),
        ("create_multi_line_expense", "Alice", ["Bob", "Charlie", "Daisy"], "ministop"),
        ("create_expense", "Charlie", ["Alice", "Bob"], "coaching"),
        ("create_expense", "Alice", ["Bob"], "booking"),
        ("validate_cash_out", "Alice", ["Bob", "Charlie"], "booking"),
        ("create_expense", "Daisy", ["Alice"], "equipment"),
        ("create_expense", "Alice", ["Bob", "Charlie"], "booking"),
        ("create_expense", "Eve", ["Frank"], "other"),
    ]

    print("\n" + "=" * 72)
    print("LEARNING LOOP — 10 successful runs + 1 failed (should NOT count)")
    print("=" * 72)

    for idx, (tool, payer, parts, cat) in enumerate(runs, start=1):
        await _simulate_run(agent_a, tool=tool, paid_by=payer, participants=parts, category=cat)
        profile = await store_a.get(user_a)
        # Side user stays empty.
        side = await store_b.get(user_b)
        print(f"\n--- Run {idx}/10: {tool} paid_by={payer} cat={cat} parts={parts}")
        print(f"   participants: {[(p.name, p.count) for p in profile.common_participants[:5]]}")
        print(f"   categories:   {[(c.name, c.count) for c in profile.common_categories[:5]]}")
        print(f"   version:      {profile.version}")
        assert side.common_participants == [], "side user must stay empty"
        assert side.common_categories == [], "side user must stay empty"

    # Failed run — must not change counts.
    before_part = (await store_a.get(user_a)).common_participants
    before_cat = (await store_a.get(user_a)).common_categories
    tool_summary_fail = [
        {
            "name": "create_expense",
            "args": {
                "paid_by_name": "Mallory",
                "category": "other",
                "participant_names": ["Oscar"],
            },
            "success": False,
        }
    ]
    await _write_back_profile(agent_a, tool_summary_fail)
    after = await store_a.get(user_a)
    assert after.common_participants == before_part
    assert after.common_categories == before_cat
    print("\n--- Failed run (success=False): counters unchanged ✓")

    # Final shape assertions.
    final = await store_a.get(user_a)
    counts_by_name = {p.name: p.count for p in final.common_participants}
    cat_counts = {c.name: c.count for c in final.common_categories}

    # Reflection bumps paid_by AND every participant per run.
    # Alice: paid 6× + participant 3× = 9
    # Bob: paid 1× + participant 7× = 8
    # Charlie: paid 1× + participant 6× = 7
    # Daisy: paid 1× + participant 1× = 2
    # Eve: paid 1× = 1, Frank: participant 1× = 1
    assert counts_by_name == {
        "Alice": 9, "Bob": 8, "Charlie": 7, "Daisy": 2, "Eve": 1, "Frank": 1,
    }, f"unexpected counts: {counts_by_name}"
    assert cat_counts == {
        "booking": 6, "ministop": 1, "coaching": 1, "equipment": 1, "other": 1,
    }, f"unexpected cats: {cat_counts}"

    sorted_names = [p.name for p in final.common_participants]
    assert sorted_names[:6] == ["Alice", "Bob", "Charlie", "Daisy", "Eve", "Frank"], sorted_names
    print(f"\n--- Final sorted (top 6): {[(p.name, p.count) for p in final.common_participants[:6]]}")
    print(f"--- Final categories:     {[(c.name, c.count) for c in final.common_categories]}")

    # Cap test: add 30 unique categories, expect cap at 20.
    cap_store = FileUserProfileStore(tmp_path / "cap")
    cap_agent = _FakeAgent(_user_id(), cap_store)
    for i in range(30):
        tool_summary = [
            {
                "name": "create_expense",
                "args": {
                    "paid_by_name": "x",
                    "category": f"cat-{i:02d}",
                    "participant_names": [],
                },
                "success": True,
            }
        ]
        await _write_back_profile(cap_agent, tool_summary)
    capped = await cap_store.get(cap_agent.session_state["user_id"])
    assert len(capped.common_categories) == 20, f"cap broken: {len(capped.common_categories)}"
    print(f"\n--- Cap test: 30 cats added → capped at {len(capped.common_categories)} ✓")

    # Profile block injection: agent sees the learning.
    agent_view = _FakeAgent(user_a, store_a)
    state: dict[str, Any] = {}
    await _inject_memory_context(agent_view, "tao booking cho Alice", state)
    last = agent_view.instructions[-1]
    print("\n--- LLM-visible profile block (rendered into instructions):")
    print("-" * 72)
    print(last)
    print("-" * 72)
    assert "Alice (9)" in last, "LLM must see Alice's count of 9"
    assert "Charlie (7)" in last
    assert "booking (6)" in last
    print("\n✓ Learning loop verified end-to-end across 10 runs.")
