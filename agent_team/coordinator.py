"""Run the fixed investigation sequence without making statistical decisions."""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from agent_team.analysts import Tool, run_analyst
from agent_team.reviewing import ReviewedFinding
from agent_team.run_log import RunLogWriter, call_logged_tool
from schemas import Finding, StoreResult, ToolEnvelope, Verdict

_CAUSES = ("online", "stock", "competition")

Analyst = Callable[[str, RunLogWriter, str, Mapping[str, Tool]], Awaitable[Finding | None]]
Reviewer = Callable[[Finding, RunLogWriter], Awaitable[ReviewedFinding | Verdict | Mapping[str, Any]]]


class Summarizer(Protocol):
    async def __call__(self, result: StoreResult, verdicts: tuple[Verdict, ...],
                       *, log_path: Path) -> str: ...


Ranker = Callable[[Sequence[Finding]], str]


@dataclass(frozen=True)
class Investigation:
    """The replay path and the values returned to the app."""

    log_path: Path
    result: StoreResult
    summary: str


async def run_investigation(
    header: Mapping[str, Any],
    *,
    has_gap: bool | Callable[[RunLogWriter], bool],
    data_check: Tool,
    build_tools: Callable[[ToolEnvelope], Mapping[str, Tool]],
    reviewer: Reviewer,
    summarize: Summarizer,
    runs_dir: Path | None = None,
    analyst: Analyst = run_analyst,
    rank_accepted: Ranker | None = None,
) -> Investigation:
    """Run one store investigation with the scan flag and injected collaborators.

    Bind data_check and build_tools to the selected world before calling.
    A callable gap check runs after data_check and can log scan evidence.
    The analyst owns its tool and finding records. The reviewer returns a
    verdict for the coordinator to append. A competition analyst callback may
    return None after logging that the world has no nearby openings.
    Summary text is returned separately
    because the frozen replay schema has no summary record.
    """
    with RunLogWriter(header, runs_dir=runs_dir) as writer:
        store_id = header["store_id"]
        quality = call_logged_tool(writer, "data_check", data_check)
        gap = has_gap(writer) if callable(has_gap) else has_gap
        tools = build_tools(quality)

        findings: list[Finding] = []
        for cause in _CAUSES:
            finding = await analyst(cause, writer, store_id, tools)
            if finding is None and cause == "competition":
                # Live preflight logs an empty rival directory. The schema
                # requires an actual opening for a competition finding.
                continue
            if finding is None:
                raise ValueError(f"{cause} analyst returned no finding")
            if (finding.run_id, finding.store_id, finding.cause) != (
                writer.run_id, store_id, cause,
            ):
                raise ValueError("finding does not match the investigation")
            findings.append(finding)

        verdicts: list[Verdict] = []
        accepted: list[Finding] = []
        for finding in findings:
            reviewed = await reviewer(finding, writer)
            if isinstance(reviewed, ReviewedFinding):
                final_finding = reviewed.finding
                if (final_finding.run_id, final_finding.store_id, final_finding.cause) != (
                    finding.run_id, finding.store_id, finding.cause,
                ):
                    raise ValueError("reviewed finding does not match the investigation")
                if reviewed.verdict is None:
                    continue
                finding = final_finding
                reviewed = reviewed.verdict
            verdict = Verdict.model_validate(reviewed)
            if (verdict.run_id, verdict.finding_id) != (writer.run_id, finding.finding_id):
                raise ValueError("verdict does not match the finding in this run")
            writer.append({"type": "verdict", **verdict.model_dump()})
            verdicts.append(verdict)
            if verdict.result == "accepted":
                accepted.append(finding)

        top_cause = None
        if not gap:
            status = "no gap"
        elif not accepted:
            status = "gap found but inconclusive"
        else:
            status = "cause accepted"
            if len(accepted) == 1:
                top_cause = accepted[0].cause
            else:
                if rank_accepted is None:
                    raise ValueError("multiple accepted causes require a deterministic ranker")
                top_cause = rank_accepted(tuple(accepted))
                if top_cause not in {finding.cause for finding in accepted}:
                    raise ValueError("ranker must select an accepted cause")

        result = StoreResult.model_validate({
            "run_id": writer.run_id, "store_id": store_id,
            "result": status, "top_cause": top_cause,
        })
        writer.append({"type": "store_result", **result.model_dump()})
        summary = await summarize(result, tuple(verdicts), log_path=writer.path)
        return Investigation(writer.path, result, summary)
