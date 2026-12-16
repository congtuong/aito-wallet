# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""The benchmark's hand-written expectations must name tools that exist.

A rename in the MCP catalogue that skips this script makes both debt turns
unwinnable: every arm runs a real tool and the grader still says "wrong-tool".
"""

import importlib.util
import sys
from pathlib import Path


def _bench():
    path = Path(__file__).resolve().parents[1] / "scripts" / "bench_agents.py"
    spec = importlib.util.spec_from_file_location("bench_agents", path)
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolve their module by name while the file is executing.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_expected_tools_are_tools_the_arms_can_call():
    bench = _bench()
    allowed = set(bench.READ_ONLY_TOOLS)
    missing = {
        turn.prompt: [t for t in turn.expected_tools if t not in allowed]
        for turn in bench.TURNS
    }
    assert not {k: v for k, v in missing.items() if v}


def _arm(bench, tools):
    return bench.Arm(
        ms=1, tokens=1, tools=tools, errors=[], answer="Nợ ròng 1,100,000 VND.",
    )


def test_standalone_debt_turn_accepts_the_pairwise_tool_alone():
    bench = _bench()
    standalone = [t for t in bench.TURNS if "nợ" in t.prompt and not t.required_groups]
    assert standalone
    for turn in standalone:
        assert _arm(bench, ["get_pairwise_debts"]).outcome(turn) == "ok", turn.prompt


def test_compound_debt_turn_needs_every_group():
    """A debt+expense question is half-answered by the debt tool alone."""
    bench = _bench()
    compound = [t for t in bench.TURNS if "nợ" in t.prompt and len(t.required_groups) == 2]
    assert compound
    for turn in compound:
        assert _arm(bench, ["get_pairwise_debts"]).outcome(turn) == "partial", turn.prompt
        assert _arm(bench, ["list_expenses"]).outcome(turn) == "partial", turn.prompt
        assert (
            _arm(bench, ["get_pairwise_debts", "list_expenses"]).outcome(turn) == "ok"
        ), turn.prompt
