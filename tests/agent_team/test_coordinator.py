"""B3 orchestration contract, exercised with the shared fixture and stub agents."""

import asyncio
from pathlib import Path
from time import perf_counter

import pytest

from agent_team.coordinator import run_investigation
from agent_team.reviewing import ReviewedFinding, make_reviewer
from agent_team.run_log import call_logged_tool
from config.constants import ACCEPT_RULE, REVIEW_RULES
from replay.reader import read_run
from schemas import Finding, StoreResult, Verdict
from tools.data_check import data_check


FIXTURE = Path(__file__).resolve().parents[2] / "fixtures/world_fixture.duckdb"
CAUSES = ("online", "stock", "competition")
SUBJECTS = {
    "online": {},
    "stock": {"categories": ["A"]},
    "competition": {"competitor_id": "C01", "event_week": "2026-W28"},
}


@pytest.mark.parametrize(("has_gap", "accepted", "expected", "ranking", "no_rival"), [
    (False, {"online"}, ("no gap", None), None, False),
    (True, set(), ("gap found but inconclusive", None), None, False),
    (True, {"online"}, ("cause accepted", "online"), None, False),
    (True, {"online", "stock"}, ("cause accepted", "stock"), "stock", False),
    (True, {"online", "stock"}, None, None, False),
    (True, {"online", "stock"}, None, "competition", False),
    (True, {"online"}, ("cause accepted", "online"), None, True),
    (True, set(), ("gap found but inconclusive", None), None, True),
])
def test_fixture_coordinator_order_outcome_and_replay(tmp_path, has_gap, accepted, expected, ranking, no_rival):
    steps = []
    header = {
        "type": "run", "run_id": "b3-mini", "store_id": "S05",
        "world": 1, "mode": "replay", "started_at": "2026-12-05T00:00:00Z",
    }

    def check(*, call_id):
        steps.append("data_check")
        return data_check(FIXTURE, call_id=call_id)

    def build_tools(evidence):
        assert steps == ["data_check"]
        assert evidence.details["duplicate_store_weeks"] == [
            {"store_id": "S05", "week": "2026-W30", "removed_rows": 2}
        ]

        def compare(*, call_id):
            return {
                "call_id": call_id, "tool": "compare_with_peers", "inputs": {},
                "estimate": None, "low": None, "high": None, "n": 0,
                "window": None, "details": {},
            }

        return {"compare_with_peers": compare}

    async def analyst(cause, writer, store_id, tools):
        steps.append(f"analyst:{cause}")
        evidence = call_logged_tool(writer, cause, tools["compare_with_peers"])
        finding = Finding.model_validate({
            "finding_id": cause, "run_id": writer.run_id, "store_id": store_id,
            "cause": cause, "subject": SUBJECTS[cause], "claim": "Fixture finding.",
            "effect": None, "low": None, "high": None, "window": {
                "start": "2026-W16", "end": "2026-W22",
            },
            "evidence_for": [], "evidence_against": [], "call_ids": [evidence.call_id],
        })
        writer.append({"type": "finding", **finding.model_dump()})
        return finding

    def nearby(*, call_id, store_id):
        return dict(call_id=call_id, tool="nearby_competitors", inputs={"store_id": store_id},
                    estimate=None, low=None, high=None, n=0, window=None, details={"competitors": []})

    no_rival_reviewer = make_reviewer({"nearby_competitors": nearby})
    verdict_causes = CAUSES[:-1] if no_rival else CAUSES

    async def reviewer(finding, writer):
        steps.append(f"review:{finding.cause}")
        if no_rival and finding.cause == "competition":
            reviewed = await no_rival_reviewer(finding, writer)
            assert isinstance(reviewed, ReviewedFinding) and reviewed.verdict is None
            return reviewed
        passes = finding.cause in accepted
        return Verdict.model_validate({
            "finding_id": finding.finding_id, "run_id": writer.run_id,
            "result": "accepted" if passes else "rejected",
            "rule": ACCEPT_RULE if passes else REVIEW_RULES[finding.cause][0],
            "reason": "Fixture rule result.", "call_ids": finding.call_ids,
            "sent_back": False,
        })

    ranked = []

    def rank_accepted(findings):
        ranked.extend(finding.cause for finding in findings)
        return ranking

    async def summarize(result, verdicts, *, log_path):
        steps.append("summary")
        assert isinstance(result, StoreResult)
        assert (result.result, result.top_cause) == expected
        assert [verdict.finding_id for verdict in verdicts] == list(verdict_causes)
        assert read_run(log_path)[-1].root.type == "store_result"
        return "Fixture summary."

    started = perf_counter()
    request = run_investigation(
        header, runs_dir=tmp_path, has_gap=has_gap, data_check=check,
        build_tools=build_tools, analyst=analyst, reviewer=reviewer, summarize=summarize,
        rank_accepted=rank_accepted if ranking is not None else None,
    )
    if expected is None:
        with pytest.raises(ValueError, match="deterministic ranker|accepted cause"):
            asyncio.run(request)
        records = read_run(tmp_path / "b3-mini.jsonl")
        assert records[-1].root.type == "verdict"
        assert "summary" not in steps
        assert ranked == (["online", "stock"] if ranking else [])
        return

    investigation = asyncio.run(request)
    assert ranked == (["online", "stock"] if ranking else [])
    assert perf_counter() - started < 90
    assert steps == [
        "data_check", *(f"analyst:{cause}" for cause in CAUSES),
        *(f"review:{cause}" for cause in CAUSES), "summary",
    ]
    assert investigation.summary == "Fixture summary."
    assert (investigation.result.result, investigation.result.top_cause) == expected
    records = read_run(investigation.log_path)
    assert records[0].model_dump() == header
    assert [row.root.type for row in records] == [
        "run", "tool_call", *("tool_call", "finding") * 3, *("verdict",) * len(verdict_causes),
        *(("tool_call",) if no_rival else ()), "store_result",
    ]
    assert {row.root.run_id for row in records} == {header["run_id"]}
    findings = {row.root.finding_id: row.root for row in records if row.root.type == "finding"}
    calls = {row.root.call_id for row in records if row.root.type == "tool_call"}
    for row in records:
        verdict = row.root
        if verdict.type == "verdict":
            assert verdict.call_ids == findings[verdict.finding_id].call_ids
            assert set(verdict.call_ids) <= calls
