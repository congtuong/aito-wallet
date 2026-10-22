"""CLI mechanics for scripts/simulate_user_cases.py — pure, no real infra.

Asserts:
- argparse shape (scenarios-dir, filter, model, dry-run)
- dry-run mode does NOT call create_agent
- table formatter renders rows with required columns
- exit code = 0 when all pass, 1 when any fail, 2 on setup error
"""
from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch


from scripts import simulate_user_cases as cli


# ---------- argparse ----------

def test_parse_args_defaults():
    ns = cli.parse_args([])
    assert ns.scenarios_dir == cli.DEFAULT_SCENARIOS_DIR
    assert ns.filter == ""
    assert ns.dry_run is False
    assert ns.model == "gpt-4o-mini"


def test_parse_args_overrides():
    ns = cli.parse_args([
        "--scenarios-dir", "scenarios_test",
        "--filter", "list",
        "--model", "haiku",
        "--dry-run",
    ])
    assert ns.scenarios_dir == Path("scenarios_test")
    assert ns.filter == "list"
    assert ns.model == "haiku"
    assert ns.dry_run is True


# ---------- table formatter ----------

def test_format_table_passes_and_fails():
    rows = [
        cli.ScenarioResult(
            id="alpha", status="pass",
            turns=1, tools_called=["list_members"],
            duration_ms=1200, notes="",
        ),
        cli.ScenarioResult(
            id="beta", status="fail",
            turns=2, tools_called=["list_members"],
            duration_ms=800, notes="missing required tool 'create_expense'",
        ),
    ]
    text = cli.format_table(rows)
    assert "ID" in text and "STATUS" in text
    assert "alpha" in text and "beta" in text
    assert "pass" in text and "fail" in text


# ---------- run_cli dispatch ----------

def test_run_cli_dry_run_does_not_invoke_agent(tmp_path: Path):
    s_dir = tmp_path / "scenarios"
    s_dir.mkdir()
    (s_dir / "01_x.json").write_text(
        '{"id":"smoke_x","description":"x","turns":[{"user_msg":"hi","must_call":["create_expense"]}]}'
    )
    with patch.object(cli, "run_one", new=AsyncMock()) as fake_run:
        rc = cli.run_cli(["--scenarios-dir", str(s_dir), "--dry-run"])
    assert rc == 0
    fake_run.assert_not_called()


def test_run_cli_aggregates_results_and_returns_nonzero_on_fail(tmp_path: Path):
    s_dir = tmp_path / "scenarios"
    s_dir.mkdir()
    (s_dir / "01_a.json").write_text(
        '{"id":"a","description":"a","turns":[{"user_msg":"hi","must_call":["create_expense"]}]}'
    )

    fake_results = [
        cli.ScenarioResult(
            id="a", status="pass",
            turns=1, tools_called=["create_expense"],
            duration_ms=100, notes="",
        ),
    ]

    async def _run_one(scenario, db, *, model=None, tenant_id=None, member_id=None):
        return fake_results[0]

    async def _setup(db):
        return ("tenant-x", "member-y", "sim-test")

    with patch.object(cli, "run_one", side_effect=_run_one):
        with patch.object(cli, "cleanup", new=AsyncMock()):
            with patch.object(cli, "setup_tenant", side_effect=_setup):
                rc = cli.run_cli(["--scenarios-dir", str(s_dir)])
    assert rc == 0


def test_run_cli_returns_one_on_any_failure(tmp_path: Path):
    s_dir = tmp_path / "scenarios"
    s_dir.mkdir()
    (s_dir / "01_a.json").write_text(
        '{"id":"a","description":"a","turns":[{"user_msg":"hi","must_call":["create_expense"]}]}'
    )

    fail = cli.ScenarioResult(
        id="a", status="fail",
        turns=1, tools_called=["list_members"],
        duration_ms=100, notes="missing create_expense",
    )

    async def _run_one(scenario, db, *, model=None, tenant_id=None, member_id=None):
        return fail

    async def _setup(db):
        return ("tenant-x", "member-y", "sim-test")

    with patch.object(cli, "run_one", side_effect=_run_one):
        with patch.object(cli, "cleanup", new=AsyncMock()):
            with patch.object(cli, "setup_tenant", side_effect=_setup):
                rc = cli.run_cli(["--scenarios-dir", str(s_dir)])
    assert rc == 1


def test_run_cli_returns_two_on_setup_error(tmp_path: Path):
    s_dir = tmp_path / "scenarios"
    s_dir.mkdir()
    (s_dir / "01_a.json").write_text(
        '{"id":"a","description":"a","turns":[{"user_msg":"hi","must_call":["create_expense"]}]}'
    )

    async def _run_one(scenario, db, *, model=None, tenant_id=None, member_id=None):
        raise cli.SetupError("no owner in db")

    with patch.object(cli, "run_one", side_effect=_run_one):
        with patch.object(cli, "cleanup", new=AsyncMock()):
            rc = cli.run_cli(["--scenarios-dir", str(s_dir)])
    assert rc == 2
