import asyncio
import json

import pytest

from agent_team.run_log import RunLogWriter
from agent_team.summary import EvidenceError, make_summarizer, validate_replay_summary
from schemas import StoreResult


def prepare_log(tmp_path, *, claim=None, reason=None):
    with RunLogWriter(dict(type="run", run_id="one", world=1, store_id="target",
                          mode="replay", started_at="now"), runs_dir=tmp_path) as writer:
        writer.append(dict(type="tool_call", run_id="one", call_id="test", tool="compare_with_peers",
                           agent="online", at="now", inputs={"untrusted": 777}, n=4,
                           window=None, estimate=0.1234, low=None, high=None,
                           details={"wording": "Recorded 42 orders."}))
        if claim is not None:
            writer.append(dict(type="finding", run_id="one", store_id="target",
                               finding_id="finding", cause="online", subject={}, claim=claim,
                               effect=None, low=None, high=None,
                               window={"start": "2026-W01", "end": "2026-W02"},
                               evidence_for=[], evidence_against=[], call_ids=["test"]))
        if reason is not None:
            writer.append(dict(type="verdict", run_id="one", finding_id="finding",
                               result="rejected", rule="online.online_growth",
                               reason=reason, call_ids=["test"], sent_back=False))
        result = StoreResult(run_id="one", store_id="target", result="no gap", top_cause=None)
        writer.append({"type": "store_result", **result.model_dump()})
    return writer.path, result


GOOD = "Store sales growth gap vs peers: 12.3 percentage points. The review is complete. The scan found no gap."
BAD = "The tool reported 777. The review is complete. The scan found no gap."


def test_rejects_unlogged_number_and_allows_one_decimal_rounding(tmp_path):
    path, _ = prepare_log(tmp_path)
    with pytest.raises(EvidenceError, match="777"):
        validate_replay_summary(path, BAD)
    validate_replay_summary(path, GOOD)


@pytest.mark.parametrize("bad_field", ["claim", "reason"])
def test_checks_claims_and_reasons(tmp_path, bad_field):
    path, _ = prepare_log(tmp_path, **{bad_field: "The tool found 999."})
    with pytest.raises(EvidenceError, match=bad_field):
        validate_replay_summary(path, GOOD)


@pytest.mark.parametrize("second", [GOOD, BAD])
def test_rewrites_once_or_falls_back(tmp_path, second):
    path, result = prepare_log(tmp_path)
    feedback = []

    async def draft(source, verdicts, correction):
        feedback.append(correction)
        return BAD if correction is None else second

    summarize = make_summarizer(draft)
    summary = asyncio.run(summarize(result, (), log_path=path))
    assert len(feedback) == 2 and "777" in feedback[1]
    assert (summary == GOOD) == (second == GOOD)
    validate_replay_summary(path, summary)


def test_observation_count_does_not_support_sales_growth(tmp_path):
    path, _ = prepare_log(tmp_path)
    with pytest.raises(EvidenceError, match="4"):
        validate_replay_summary(path, "Sales grew by 4%. The scan is complete. The review is complete.")


@pytest.mark.parametrize("patch", [
    {"effect": 999},
    {"low": 999},
    {"high": 999},
    {"evidence_for": ["Sales rose 999%."]},
    {"evidence_against": ["Sales rose 999%."]},
])
def test_replay_validates_displayed_finding_fields(tmp_path, patch):
    path, _ = prepare_log(tmp_path, claim="The tool checked the evidence.")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[2].update(patch)
    path.write_text("".join(json.dumps(record) + "\n" for record in records))
    with pytest.raises(EvidenceError, match="finding"):
        validate_replay_summary(path, "The review is complete.")


def test_finding_cannot_use_another_calls_supported_metric(tmp_path):
    path, _ = prepare_log(tmp_path, claim="The tool checked the evidence.")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[2]["claim"] = "Online order growth gap vs peers: 12.3 percentage points."
    records.insert(2, {**records[1], "call_id": "online", "tool": "channel_split"})
    path.write_text("".join(json.dumps(record) + "\n" for record in records))

    with pytest.raises(EvidenceError, match="finding claim"):
        validate_replay_summary(path, "The review is complete.")


def test_finding_can_use_the_matching_typed_interval(tmp_path):
    path, _ = prepare_log(tmp_path, claim="Store sales growth gap vs peers: 12.3 percentage points.")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[1].update(low=0.1, high=0.15)
    records[2].update(effect=0.1234, low=0.1, high=0.15)
    path.write_text("".join(json.dumps(record) + "\n" for record in records))

    validate_replay_summary(path, GOOD)


def test_default_summary_uses_sol_fast(tmp_path, monkeypatch):
    from agent_team.summary import make_summary_agent

    async def check_request(agent, *_args, **_kwargs):
        assert agent.model == "gpt-6.2-sol"
        assert agent.model_settings.extra_args["service_tier"] == "priority"
        raise RuntimeError("request captured")

    monkeypatch.setattr("agent_team.summary.Runner.run", check_request)
    path, result = prepare_log(tmp_path)
    with pytest.raises(RuntimeError, match="request captured"):
        asyncio.run(make_summary_agent()(result, [], log_path=path))
