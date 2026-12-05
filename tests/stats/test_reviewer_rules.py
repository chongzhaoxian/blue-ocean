from typing import Any

import pytest

from config.constants import ACCEPT_RULE, CATEGORIES, REVIEW_RULES
from review.rules import review_competition, review_online, review_stock

STORE = "S05"
EVENT_WEEK = "2026-W28"
COMPETITOR = "C01"
ANALYST_CALL_ID = "analyst-evidence"
RIVALS_CALL_ID = "reviewer-rivals"
REVIEW_CALL_ID = "reviewer-evidence"


class LoggedCall:
    def __init__(self, evidence: dict[str, Any]) -> None:
        self.evidence = evidence
        self.rivals = [{"competitor_id": COMPETITOR, "open_week": EVENT_WEEK}]
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, tool: str, /, **inputs: Any) -> dict[str, Any]:
        self.calls.append((tool, inputs))
        if tool == "nearby_competitors":
            return {"call_id": RIVALS_CALL_ID, "details": {"competitors": self.rivals}}
        return {
            "call_id": REVIEW_CALL_ID,
            "tool": tool,
            "inputs": inputs,
            "window": None,
            **self.evidence,
        }


def finding(cause: str, subject: dict[str, Any]) -> dict[str, Any]:
    return {
        "finding_id": "finding",
        "run_id": "run",
        "store_id": STORE,
        "cause": cause,
        "subject": subject,
        "claim": "The proposed cause explains the slowdown.",
        "effect": -1,
        "low": -1,
        "high": -1,
        "window": None,
        "evidence_for": [],
        "evidence_against": [],
        "call_ids": [ANALYST_CALL_ID],
    }


def comparison(
    estimate: float | None, low: float | None, high: float | None
) -> dict[str, float | int | None]:
    return {"estimate": estimate, "low": low, "high": high, "n": 20}


@pytest.mark.parametrize(
    ("pre_event", "local_step", "placebos", "expected_rule"),
    [
        (
            comparison(-0.12, -0.14, -0.10),
            comparison(0.0, -0.03, 0.03),
            [],
            REVIEW_RULES["competition"][0],
        ),
        (
            comparison(0.0, -0.02, 0.02),
            comparison(-0.02, -0.06, 0.0),
            [-0.06, -0.02, 0.01],
            REVIEW_RULES["competition"][1],
        ),
        (
            comparison(0.0, -0.02, 0.02),
            comparison(-0.12, -0.16, -0.08),
            [-0.12, -0.12, -0.12],
            REVIEW_RULES["competition"][2],
        ),
        (
            comparison(0.0, -0.02, 0.02),
            comparison(-0.12, -0.16, -0.08),
            [],
            REVIEW_RULES["competition"][2],
        ),
        (
            {},
            comparison(-0.12, -0.16, -0.08),
            [-0.02, -0.01, 0.02],
            REVIEW_RULES["competition"][0],
        ),
        (
            comparison(0.0, -0.02, 0.0),
            comparison(-0.12, -0.16, -0.08),
            [-0.02, -0.01, 0.02],
            ACCEPT_RULE,
        ),
    ],
    ids=["already-down", "no-step", "placebo-tie", "no-placebos", "no-pre-window", "new-step"],
)
def test_competition_checks_frozen_order_and_fresh_evidence(
    pre_event, local_step, placebos, expected_rule
) -> None:
    evidence = LoggedCall({
        **local_step,
        "details": {"pre_event": pre_event, "placebo_steps": placebos},
    })
    claim = finding("competition", {"competitor_id": COMPETITOR, "event_week": EVENT_WEEK})

    verdict = review_competition(claim, evidence, sent_back=True)

    assert evidence.calls == [
        ("nearby_competitors", {"store_id": STORE}),
        ("before_after", {"store_id": STORE, "event_week": EVENT_WEEK, "placebo": True}),
    ]
    assert verdict == {
        "finding_id": claim["finding_id"],
        "run_id": claim["run_id"],
        "result": "accepted" if expected_rule == ACCEPT_RULE else "rejected",
        "rule": expected_rule,
        "reason": verdict["reason"],
        "call_ids": [RIVALS_CALL_ID, REVIEW_CALL_ID],
        "sent_back": True,
    }
    assert verdict["reason"]
    assert not any(char.isdigit() for char in verdict["reason"])


@pytest.mark.parametrize(
    ("online_growth", "combined_gap", "expected_rule"),
    [
        (
            comparison(0.1, 0.0, 0.2),
            comparison(-0.5, -0.7, -0.3),
            REVIEW_RULES["online"][0],
        ),
        (
            comparison(0.15, 0.1, 0.2),
            comparison(-0.10, -0.13, -0.07),
            REVIEW_RULES["online"][1],
        ),
        (
            comparison(0.15, 0.1, 0.2),
            comparison(0.10, 0.07, 0.13),
            REVIEW_RULES["online"][1],
        ),
        (
            comparison(0.15, 0.1, 0.2),
            comparison(0.0, 0.0, 0.01),
            ACCEPT_RULE,
        ),
    ],
    ids=["growth-touches-null", "combined-still-down", "combined-above-null", "shift"],
)
def test_online_requires_growth_and_balanced_combined_sales(
    online_growth, combined_gap, expected_rule
) -> None:
    evidence = LoggedCall({**online_growth, "details": {"combined_gap": combined_gap}})

    verdict = review_online(finding("online", {}), evidence)

    assert evidence.calls == [("channel_split", {"store_id": STORE})]
    assert verdict["rule"] == expected_rule
    assert verdict["result"] == ("accepted" if expected_rule == ACCEPT_RULE else "rejected")
    assert verdict["call_ids"] == [REVIEW_CALL_ID]
    assert verdict["sent_back"] is False


@pytest.mark.parametrize(
    ("selected", "no_peer_rise", "no_own_rise", "remaining_gap", "expected_rule"),
    [
        (
            ("C", "D"),
            "D",
            None,
            comparison(-0.10, -0.15, -0.05),
            REVIEW_RULES["stock"][0],
        ),
        (
            ("C", "D"),
            None,
            None,
            comparison(-0.10, -0.15, -0.05),
            REVIEW_RULES["stock"][1],
        ),
        (("C", "D"), None, "D", comparison(0.0, -0.02, 0.02), REVIEW_RULES["stock"][0]),
        (CATEGORIES, None, None, comparison(None, None, None), REVIEW_RULES["stock"][1]),
        (("C", "D"), None, None, comparison(0.0, -0.02, 0.02), ACCEPT_RULE),
    ],
    ids=["no-peer-rise", "drop-not-contained", "no-own-rise", "no-other-categories", "stock-rise"],
)
def test_stock_requires_each_named_category_and_a_comparison_on_remaining_sales(
    selected, no_peer_rise, no_own_rise, remaining_gap, expected_rule
) -> None:
    categories = {
        category: {
            "oos_change": comparison(0.0, -0.10, 0.10)
            if category == no_peer_rise
            else comparison(2.0, 1.0, 3.0),
            "own_oos_change": comparison(-0.08, -0.14, -0.02)
            if category == no_own_rise
            else comparison(2.0, 1.0, 3.0),
        }
        for category in selected
    }
    evidence = LoggedCall({
        **comparison(None, None, None),
        "details": {"categories": categories, "remaining_sales_gap": remaining_gap},
    })
    claim = finding("stock", {"categories": list(selected)})

    verdict = review_stock(claim, evidence)

    assert evidence.calls == [("stock_history", {"store_id": STORE, "categories": selected})]
    assert verdict["rule"] == expected_rule
    assert verdict["result"] == ("accepted" if expected_rule == ACCEPT_RULE else "rejected")
    assert verdict["call_ids"] == [REVIEW_CALL_ID]


def test_stock_finding_requires_a_named_category() -> None:
    evidence = LoggedCall({
        **comparison(None, None, None),
        "details": {"categories": {}, "remaining_sales_gap": comparison(0.0, -0.02, 0.02)},
    })

    with pytest.raises(ValueError, match="at least one category"):
        review_stock(finding("stock", {"categories": []}), evidence)

    assert evidence.calls == []


@pytest.mark.parametrize("rivals", [[], [{"competitor_id": COMPETITOR, "open_week": "2026-W27"}]])
def test_competition_subject_must_match_a_logged_nearby_opening(rivals) -> None:
    evidence = LoggedCall({
        **comparison(-0.12, -0.16, -0.08),
        "details": {"pre_event": comparison(0, -0.02, 0.02), "placebo_steps": [0]},
    })
    evidence.rivals = rivals
    claim = finding("competition", {"competitor_id": COMPETITOR, "event_week": EVENT_WEEK})
    with pytest.raises(ValueError, match="nearby opening"):
        review_competition(claim, evidence)
    assert evidence.calls == [("nearby_competitors", {"store_id": STORE})]
