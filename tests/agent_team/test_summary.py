import asyncio

import pytest

from agent_team.run_log import RunLogWriter
from agent_team.summary import EvidenceError, make_summarizer, validate_replay_summary
from schemas import StoreResult


def prepare_log(tmp_path, *, claim=None, reason=None):
    with RunLogWriter(dict(type="run", run_id="one", world=1, store_id="target",
                          mode="replay", started_at="now"), runs_dir=tmp_path) as writer:
        writer.append(dict(type="tool_call", run_id="one", call_id="test", tool="test",
                           agent="online", at="now", inputs={"untrusted": 777}, n=4,
                           window=None, estimate=12.34, low=None, high=None,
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


GOOD = "The tool reported 12.3. It recorded 42 orders. The scan found no gap."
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
