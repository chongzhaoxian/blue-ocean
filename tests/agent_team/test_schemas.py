import json

import pytest
from pydantic import ValidationError

from schemas import Finding, RunLogLine, StoreResult, ToolEnvelope, Verdict
from schemas import TestCard as CardSchema


WINDOW = {"start": "2025-W03", "end": "2025-W08"}
STAMP = "2025-02-23T12:00:00Z"
RUN = {"run_id": "run-demo", "store_id": "target"}
ENVELOPE = {
    "call_id": "call-demo", "tool": "data_check", "inputs": {"store_id": "target"},
    "estimate": None, "low": None, "high": None, "n": 0, "window": None,
    "details": {"repaired": []},
}
FINDING = {
    **RUN, "finding_id": "finding-demo", "cause": "online", "subject": {},
    "claim": "Sales moved online", "effect": 0.12, "low": 0.07, "high": 0.19,
    "window": WINDOW, "evidence_for": ["Online sales rose"], "evidence_against": [],
    "call_ids": ["call-demo"],
}
VERDICT = {
    "run_id": RUN["run_id"], "finding_id": FINDING["finding_id"], "result": "accepted",
    "rule": "accept.all_rules_passed", "reason": "Both checks passed",
    "call_ids": ["call-demo"], "sent_back": False,
}
RESULT = {**RUN, "result": "cause accepted", "top_cause": "online"}
CARD = {
    "card_id": "card-demo", "run_id": RUN["run_id"], "action": "Promote click and collect",
    "treated": {"store_id": "target"}, "control_ids": ["peer-a", "peer-b", "peer-c"],
    "metric": "Combined in-store and catchment-online sales", "weeks": 6,
    "approved_at": STAMP,
}
LOG_LINES = [
    {"type": "run", **RUN, "world": 1, "mode": "replay", "started_at": STAMP},
    {"type": "tool_call", "run_id": RUN["run_id"], **ENVELOPE, "agent": "data_check", "at": STAMP},
    {"type": "finding", **FINDING},
    {"type": "verdict", **VERDICT},
    {"type": "store_result", **RESULT},
    {"type": "test_card", **CARD},
]


@pytest.mark.parametrize(("schema", "record"), [
    (ToolEnvelope, ENVELOPE),
    (Finding, FINDING),
    (Verdict, VERDICT),
    (StoreResult, RESULT),
    (CardSchema, CARD),
    *((RunLogLine, line) for line in LOG_LINES),
])
def test_wire_record_round_trips_and_requires_every_field(schema, record):
    parsed = schema.model_validate_json(json.dumps(record))
    assert json.loads(parsed.model_dump_json(exclude_unset=True)) == record
    for field in record:
        incomplete = {key: value for key, value in record.items() if key != field}
        with pytest.raises(ValidationError):
            schema.model_validate(incomplete)


@pytest.mark.parametrize(("schema", "record", "field", "invalid"), [
    (ToolEnvelope, ENVELOPE, "n", -1),
    (ToolEnvelope, ENVELOPE, "estimate", float("nan")),
    (Finding, FINDING, "cause", "other"),
    (Finding, FINDING, "subject", {"categories": ["A"]}),
    (Finding, FINDING, "window", {"start": "2025-W08", "end": "2025-W03"}),
    (Verdict, VERDICT, "result", "accept"),
    (Verdict, VERDICT, "rule", "online.unfrozen_rule"),
    (Verdict, VERDICT, "rule", "online.combined_gap"),
    (StoreResult, RESULT, "result", "gap found, cause inconclusive"),
    (StoreResult, RESULT, "top_cause", None),
    (CardSchema, CARD, "weeks", 0),
    (RunLogLine, LOG_LINES[0], "type", "summary"),
    (RunLogLine, LOG_LINES[0], "mode", "offline"),
])
def test_invalid_wire_fields_are_rejected(schema, record, field, invalid):
    with pytest.raises(ValidationError):
        schema.model_validate({**record, field: invalid})


@pytest.mark.parametrize(("cause", "subject"), [
    ("stock", {"categories": ["A", "B"]}),
    ("competition", {"competitor_id": "rival-demo", "event_week": "2025-W08"}),
])
def test_other_finding_subjects_match_the_cause(cause, subject):
    Finding.model_validate({**FINDING, "cause": cause, "subject": subject})
    with pytest.raises(ValidationError):
        Finding.model_validate({**FINDING, "cause": cause, "subject": {}})


def test_other_store_states_and_rejected_verdict():
    for result in ("no gap", "gap found but inconclusive"):
        StoreResult.model_validate({**RESULT, "result": result, "top_cause": None})
    Verdict.model_validate({
        **VERDICT, "result": "rejected", "rule": "competition.pre_event_level",
    })


def test_test_card_names_treated_categories_for_a_stock_action():
    treated = {"store_id": "target", "categories": ["A", "B"]}
    assert CardSchema.model_validate({**CARD, "treated": treated}).model_dump()["treated"] == treated
