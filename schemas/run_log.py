"""Validate each flat JSONL record by its type."""

from typing import Annotated, Literal

from pydantic import Field, RootModel

from schemas.records import Finding, Identifier, RunRecord, StoreResult, TestCard, ToolEnvelope, Verdict


class RunHeader(RunRecord):
    type: Literal["run"]
    world: int
    store_id: Identifier
    mode: Literal["live", "replay"]
    started_at: str


class ToolCallLine(ToolEnvelope, RunRecord):
    type: Literal["tool_call"]
    agent: Identifier
    at: str


class FindingLine(Finding):
    type: Literal["finding"]


class VerdictLine(Verdict):
    type: Literal["verdict"]


class StoreResultLine(StoreResult):
    type: Literal["store_result"]


class TestCardLine(TestCard):
    type: Literal["test_card"]


LogRecord = Annotated[
    RunHeader | ToolCallLine | FindingLine | VerdictLine | StoreResultLine | TestCardLine,
    Field(discriminator="type"),
]


class RunLogLine(RootModel[LogRecord]):
    """JSONL validation and serialization for one run record."""
