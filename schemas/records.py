"""The frozen tool envelope and investigation records."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    JsonValue,
    NonNegativeInt,
    PositiveInt,
    StringConstraints,
    model_validator,
)

from config.constants import ACCEPT_RULE, REVIEW_RULES

Cause = Literal["online", "stock", "competition"]
Identifier = Annotated[str, StringConstraints(min_length=1)]
_RULE_NAMES = (ACCEPT_RULE, *(rule for rules in REVIEW_RULES.values() for rule in rules))


def _check_week(value: str) -> str:
    date.fromisoformat(f"{value}-1")
    return value


Week = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9]{4}-W[0-9]{2}$"),
    AfterValidator(_check_week),
]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Window(Record):
    start: Week
    end: Week

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.end < self.start:
            raise ValueError("window end must be on or after its start")
        return self


class ToolEnvelope(Record):
    call_id: Identifier
    tool: Identifier
    inputs: dict[str, JsonValue]
    estimate: FiniteFloat | None
    low: FiniteFloat | None
    high: FiniteFloat | None
    n: NonNegativeInt
    window: Window | None
    details: dict[str, JsonValue]


class OnlineSubject(Record):
    """Online findings have an empty subject object."""


class StockSubject(Record):
    categories: Annotated[list[Identifier], Field(min_length=1)]


class CompetitionSubject(Record):
    competitor_id: Identifier
    event_week: Week


_SUBJECT_BY_CAUSE = {
    "online": OnlineSubject,
    "stock": StockSubject,
    "competition": CompetitionSubject,
}


class RunRecord(Record):
    run_id: Identifier


class Finding(RunRecord):
    finding_id: Identifier
    store_id: Identifier
    cause: Cause
    subject: OnlineSubject | StockSubject | CompetitionSubject
    claim: str
    effect: FiniteFloat | None
    low: FiniteFloat | None
    high: FiniteFloat | None
    window: Window
    evidence_for: list[str]
    evidence_against: list[str]
    call_ids: list[Identifier]

    @model_validator(mode="after")
    def check_subject(self) -> Self:
        if not isinstance(self.subject, _SUBJECT_BY_CAUSE[self.cause]):
            raise ValueError(f"subject does not match the {self.cause} cause")
        return self


class Verdict(RunRecord):
    finding_id: Identifier
    result: Literal["accepted", "rejected"]
    rule: Annotated[str, Field(json_schema_extra={"enum": list(_RULE_NAMES)})]
    reason: str
    call_ids: list[Identifier]
    sent_back: bool

    @model_validator(mode="after")
    def check_rule(self) -> Self:
        if self.rule not in _RULE_NAMES:
            raise ValueError("rule must be a frozen reviewer rule name")
        if (self.result == "accepted") != (self.rule == ACCEPT_RULE):
            raise ValueError("verdict result must agree with the rule")
        return self


class StoreResult(RunRecord):
    store_id: Identifier
    result: Literal["no gap", "gap found but inconclusive", "cause accepted"]
    top_cause: Cause | None

    @model_validator(mode="after")
    def check_top_cause(self) -> Self:
        if (self.result == "cause accepted") != (self.top_cause is not None):
            raise ValueError("top_cause must be set exactly when a cause is accepted")
        return self


class TreatedStore(Record):
    store_id: Identifier


class TreatedCategories(TreatedStore):
    categories: Annotated[list[Identifier], Field(min_length=1)]


class TestCard(RunRecord):
    card_id: Identifier
    action: str
    treated: TreatedStore | TreatedCategories
    control_ids: list[Identifier]
    metric: str
    weeks: PositiveInt
    approved_at: str
