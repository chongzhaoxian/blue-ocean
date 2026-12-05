"""Frozen decisions based on evidence gathered through the reviewer's logged tools."""

from collections.abc import Mapping
from math import isfinite
from numbers import Real
from typing import Any, Literal, Protocol, TypedDict

from numpy import percentile

from config.constants import ACCEPT_RULE, PLACEBO_PCT, REVIEW_RULES


class LoggedToolCall(Protocol):
    """B1 supplies the world context, assigns a call ID and records each returned envelope."""

    def __call__(self, tool: str, /, **inputs: Any) -> Mapping[str, Any]: ...


class Verdict(TypedDict):
    finding_id: str
    run_id: str
    result: Literal["accepted", "rejected"]
    rule: str
    reason: str
    call_ids: list[str]
    sent_back: bool


def _verdict(
    finding: Mapping[str, Any],
    call_ids: list[str],
    sent_back: bool,
    rule: str,
    reason: str,
) -> Verdict:
    return {
        "finding_id": finding["finding_id"],
        "run_id": finding["run_id"],
        "result": "accepted" if rule == ACCEPT_RULE else "rejected",
        "rule": rule,
        "reason": reason,
        "call_ids": call_ids,
        "sent_back": sent_back,
    }


def _finite(value: object) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)


def _interval(comparison: object) -> tuple[float, float] | None:
    if not isinstance(comparison, Mapping):
        return None
    low, high = comparison.get("low"), comparison.get("high")
    if not _finite(low) or not _finite(high) or low > high:
        return None
    return float(low), float(high)


def _above_null(comparison: object) -> bool:
    bounds = _interval(comparison)
    return bounds is not None and bounds[0] > 0


def _contains_null(comparison: object) -> bool:
    bounds = _interval(comparison)
    return bounds is not None and bounds[0] <= 0 <= bounds[1]


def review_competition(
    finding: Mapping[str, Any], call_tool: LoggedToolCall, *, sent_back: bool = False
) -> Verdict:
    """Validate the named opening, then review pre-opening, step and placebo evidence.

    An invalid subject raises ValueError so the caller can request a corrected finding.
    """
    store_id = finding["store_id"]
    subject = finding["subject"]
    directory = call_tool("nearby_competitors", store_id=store_id)
    if not any(
        rival["competitor_id"] == subject["competitor_id"]
        and rival["open_week"] == subject["event_week"]
        for rival in directory["details"]["competitors"]
    ):
        raise ValueError("Competition subject must match a logged nearby opening.")

    evidence = call_tool(
        "before_after",
        store_id=store_id,
        event_week=subject["event_week"],
        placebo=True,
    )
    call_ids = [directory["call_id"], evidence["call_id"]]
    pre_event_rule, local_step_rule, placebo_rule = REVIEW_RULES["competition"]
    details = evidence["details"]

    pre_event = _interval(details.get("pre_event"))
    if pre_event is None:
        return _verdict(
            finding, call_ids, sent_back, pre_event_rule,
            "The review could not establish a pre-opening sales baseline.",
        )
    if pre_event[1] < 0:
        return _verdict(
            finding, call_ids, sent_back, pre_event_rule,
            "Sales were already below baseline before the competitor opened.",
        )

    local_step = _interval(evidence)
    if local_step is None or local_step[1] >= 0:
        return _verdict(
            finding, call_ids, sent_back, local_step_rule,
            "There was no clear sales drop at the opening.",
        )

    step = evidence.get("estimate")
    placebo_steps = details.get("placebo_steps") or []
    if not _finite(step) or not placebo_steps or not all(_finite(peer) for peer in placebo_steps):
        return _verdict(
            finding, call_ids, sent_back, placebo_rule,
            "The review had insufficient evidence to compare the drop with peers.",
        )

    if step >= percentile(placebo_steps, PLACEBO_PCT):
        return _verdict(
            finding, call_ids, sent_back, placebo_rule,
            "The sales drop at the opening was too small relative to peer placebo changes.",
        )
    return _verdict(
        finding, call_ids, sent_back, ACCEPT_RULE,
        "Sales fell at the opening, and the drop was unusually large compared with peers.",
    )


def review_online(
    finding: Mapping[str, Any], call_tool: LoggedToolCall, *, sent_back: bool = False
) -> Verdict:
    """Review online growth against peers and the combined sales gap on a fresh channel split."""
    evidence = call_tool("channel_split", store_id=finding["store_id"])
    call_ids = [evidence["call_id"]]
    growth_rule, combined_rule = REVIEW_RULES["online"]
    if not _above_null(evidence):
        return _verdict(
            finding, call_ids, sent_back, growth_rule,
            "The review could not establish that catchment online orders grew faster than at peers.",
        )
    if not _contains_null(evidence["details"].get("combined_gap")):
        return _verdict(
            finding, call_ids, sent_back, combined_rule,
            "The review could not establish that the gap closed when online sales were included.",
        )
    return _verdict(
        finding, call_ids, sent_back, ACCEPT_RULE,
        "Catchment online orders grew faster than at peers, and combined sales showed no clear gap.",
    )


def review_stock(
    finding: Mapping[str, Any], call_tool: LoggedToolCall, *, sent_back: bool = False
) -> Verdict:
    """Review out-of-stock changes in the named categories and sales in the other categories."""
    categories = tuple(finding["subject"]["categories"])
    if not categories:
        raise ValueError("Stock findings must name at least one category.")
    evidence = call_tool("stock_history", store_id=finding["store_id"], categories=categories)
    call_ids = [evidence["call_id"]]
    rise_rule, spread_rule = REVIEW_RULES["stock"]
    details = evidence["details"]
    category_evidence = details.get("categories", {})
    for category in categories:
        comparisons = category_evidence.get(category, {})
        if not _above_null(comparisons.get("own_oos_change")) or not _above_null(
            comparisons.get("oos_change")
        ):
            return _verdict(
                finding, call_ids, sent_back, rise_rule,
                "The review could not establish an out-of-stock rise in every named category "
                "against its baseline and peers.",
            )
    if not _contains_null(details.get("remaining_sales_gap")):
        return _verdict(
            finding, call_ids, sent_back, spread_rule,
            "The review could not establish that the sales gap was limited to the named categories.",
        )
    return _verdict(
        finding, call_ids, sent_back, ACCEPT_RULE,
        "Out-of-stock days rose in the named categories, and the other categories showed no clear gap.",
    )
