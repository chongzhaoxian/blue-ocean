import asyncio
from pathlib import Path
from shutil import copyfile

import duckdb
import pytest

from agent_team.live import run_live
from agent_team.run_log import RunLogWriter
from agent_team.summary import make_summarizer
from replay.reader import read_run
from tests.agent_team.test_analysts import ScriptedModel, header


@pytest.mark.parametrize("has_rival", [True, False])
def test_live_wires_fixture_to_sdk_and_reviewer(tmp_path, monkeypatch, has_rival):
    from agent_team import live

    async def scripted(cause, writer, store_id, tools, **kwargs):
        tool, subject = {
            "online": ("compare_with_peers", {}),
            "stock": ("stock_history", {"categories": ["A"]}),
            "competition": ("nearby_competitors",
                            {"competitor_id": "C01", "event_week": "2026-W28"}),
        }[cause]
        model = ScriptedModel(cause, tool, subject, "The tool provides evidence for review.",
                              overrides={"run_id": writer.run_id})
        from agent_team.analysts import run_analyst
        return await run_analyst(cause, writer, store_id, tools, model=model)

    async def draft(*args):
        return "The scan found a gap. The evidence is inconclusive. The log contains the checks."

    monkeypatch.setattr(live, "run_analyst", scripted)
    monkeypatch.setattr(live, "make_summary_agent", lambda **kw: make_summarizer(draft))
    monkeypatch.setattr(live, "make_revision_runner", lambda *args, **kw: None)
    fixture = Path(__file__).resolve().parents[2] / "fixtures/world_fixture.duckdb"
    if not has_rival:
        fixture = Path(copyfile(fixture, tmp_path / "no-rival.duckdb"))
        with duckdb.connect(str(fixture)) as connection:
            connection.execute("DELETE FROM syn_competitors")
    result = asyncio.run(run_live(fixture, "S05", seed=1, runs_dir=tmp_path))
    records = [row.root for row in read_run(result.log_path)]
    assert records[0].mode == "live"
    assert {row.tool for row in records if row.type == "tool_call"} >= {"data_check", "scan"}
    assert any(row.type == "verdict" and row.rule == "competition.pre_event_level"
               for row in records) == has_rival
    assert any(row.type == "tool_call" and row.tool == "nearby_competitors"
               for row in records)
    assert result.result.result == "gap found but inconclusive"


@pytest.mark.parametrize("folder", ["sealed", "SEALED"])
def test_live_refuses_protected_paths_before_any_io(tmp_path, monkeypatch, folder):
    from agent_team import live

    def unexpected(*args, **kwargs):
        pytest.fail("A tool was dispatched for a protected path")

    monkeypatch.setattr(live, "scan", unexpected)
    with pytest.raises(ValueError, match="protected"):
        asyncio.run(run_live(tmp_path / folder / "world.duckdb", "S05", seed=1))
    with pytest.raises(ValueError, match="protected"):
        asyncio.run(run_live(tmp_path / "world.duckdb", "S05", seed=1,
                             runs_dir=tmp_path / folder))
    with pytest.raises(ValueError, match="protected"):
        RunLogWriter(header(), runs_dir=tmp_path / folder)
    with pytest.raises(ValueError, match="protected"):
        read_run(tmp_path / folder / "run.jsonl")
    assert not (tmp_path / folder).exists()


def test_sealed_path_guard_resolves_directory_links(tmp_path):
    target = tmp_path / "sealed"
    target.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlink creation is unavailable")
    with pytest.raises(ValueError, match="protected"):
        read_run(alias / "run.jsonl")
