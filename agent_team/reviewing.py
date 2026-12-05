"""Adapt Role D's deterministic reviewer rules to the B3 coordinator."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass

from agents import Model

from agent_team.analysts import Tool, run_analyst
from agent_team.run_log import RunLogWriter, call_logged_tool
from review.rules import review_competition, review_online, review_stock
from schemas import Finding, Verdict

_RULES = {"online": review_online, "stock": review_stock, "competition": review_competition}
_ALLOWED = {
    "online": {"channel_split"},
    "stock": {"stock_history"},
    "competition": {"nearby_competitors", "before_after"},
}

Revision = Callable[[Finding, str, RunLogWriter], Awaitable[Finding]]


@dataclass(frozen=True)
class ReviewedFinding:
    finding: Finding
    verdict: Verdict


def make_reviewer(tools: Mapping[str, Tool], *, revise: Revision | None = None):
    """Bind trusted, world-scoped D6 tools. The analyst owns revision logging."""
    bound = dict(tools)

    async def review(finding: Finding, writer: RunLogWriter) -> ReviewedFinding:
        allowed = _ALLOWED[finding.cause]

        def call_tool(name: str, /, **inputs):
            if (name not in allowed or name not in bound
                    or inputs.get("store_id") != finding.store_id):
                raise ValueError(f"reviewer tool not available for this finding: {name}")
            return call_logged_tool(writer, "reviewer", bound[name], **inputs).model_dump(mode="json")

        rule = _RULES[finding.cause]
        try:
            verdict = Verdict.model_validate(rule(finding.model_dump(), call_tool))
        except ValueError as exc:
            if (revise is None or finding.cause != "competition"
                    or str(exc) != "Competition subject must match a logged nearby opening."):
                raise
            verdict = None
            reason = str(exc)
        else:
            reason = verdict.reason

        if revise is None or (verdict is not None and verdict.result == "accepted"):
            return ReviewedFinding(finding, verdict)

        revised = await revise(finding.model_copy(deep=True), reason, writer)
        if (revised.run_id, revised.store_id, revised.cause) != (
            finding.run_id, finding.store_id, finding.cause,
        ) or revised.finding_id == finding.finding_id:
            raise ValueError("revision must use a new finding ID for the same run, store and cause")
        if revised.run_id != writer.run_id:
            raise ValueError("revision does not belong to the current run")
        final = Verdict.model_validate(rule(revised.model_dump(), call_tool, sent_back=True))
        return ReviewedFinding(revised, final)

    return review


def make_revision_runner(tools: Mapping[str, Tool], *, model: str | Model | None = None) -> Revision:
    """Send reviewer feedback to the original cause's B2 analyst."""
    async def revise(finding: Finding, reason: str, writer: RunLogWriter) -> Finding:
        return await run_analyst(
            finding.cause, writer, finding.store_id, tools, model=model,
            revision=(finding, reason),
        )

    return revise
