import asyncio
from functools import partial
from pathlib import Path

import pytest

from agent_team.reviewing import make_reviewer
from agent_team.run_log import RunLogWriter
from replay.reader import read_run
from schemas import Finding
from tools.before_after import before_after
from tools.nearby_competitors import nearby_competitors


@pytest.mark.parametrize("unmatched_revision", [False, True])
def test_real_fixture_rule_remains_authoritative_after_one_revision(tmp_path, unmatched_revision):
    fixture = Path(__file__).resolve().parents[2] / "fixtures/world_fixture.duckdb"
    header = dict(type="run", run_id="mini", store_id="S05", world=1,
                  mode="replay", started_at="2026-12-05T00:00:00Z")
    original = Finding.model_validate(dict(
        finding_id="initial", run_id="mini", store_id="S05", cause="competition",
        subject={"competitor_id": "C01", "event_week": "2026-W28"},
        claim="The rival might explain the decline.", effect=None, low=None, high=None,
        window={"start": "2026-W16", "end": "2026-W28"}, evidence_for=[],
        evidence_against=[], call_ids=[],
    ))
    attempts = []

    async def revise(finding, reason, writer):
        attempts.append(reason)
        revised = Finding.model_validate({
            **finding.model_dump(), "finding_id": "revised",
            "claim": "The rival opened after sales began falling.",
        })
        if unmatched_revision:
            revised = revised.model_copy(update={"subject": revised.subject.model_copy(
                update={"competitor_id": "unmatched"}
            )})
        writer.append({"type": "finding", **revised.model_dump()})
        return revised

    reviewer = make_reviewer({
        "nearby_competitors": partial(nearby_competitors, fixture),
        "before_after": partial(before_after, fixture),
    }, revise=revise)
    with RunLogWriter(header, runs_dir=tmp_path) as writer:
        writer.append({"type": "finding", **original.model_dump()})
        reviewed = asyncio.run(reviewer(original, writer))
    assert len(attempts) == 1 and "already below baseline" in attempts[0]
    if unmatched_revision:
        assert reviewed.finding.finding_id == "revised"
        assert reviewed.verdict is None
        assert [row.root.tool for row in read_run(writer.path) if row.root.type == "tool_call"] == [
            "nearby_competitors", "before_after", "nearby_competitors",
        ]
        return
    assert reviewed.finding.finding_id == reviewed.verdict.finding_id == "revised"
    assert reviewed.verdict.result == "rejected"
    assert reviewed.verdict.rule == "competition.pre_event_level"
    assert reviewed.verdict.sent_back
    calls = [line.root.call_id for line in read_run(writer.path) if line.root.type == "tool_call"]
    assert len(calls) == 4
    assert reviewed.verdict.call_ids == calls[2:]
    assert original.finding_id == "initial"
