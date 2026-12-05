"""Check model-written numbers against the metric and unit of cited evidence."""

import re
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal, ROUND_HALF_UP, localcontext
from math import isfinite
from typing import TypeGuard

from config.constants import CATEGORIES
from schemas import Finding, ToolEnvelope


class EvidenceError(ValueError):
    """A report contains a number without matching tool evidence."""


_METRICS = {
    "compare_with_peers": ("Store sales growth gap vs peers", "percentage points", 100),
    "channel_split": ("Online order growth gap vs peers", "percentage points", 100),
    "before_after": ("Opening step in sales growth gap", "percentage points", 100),
    "stock_history": ("Stockout-day change vs peers", "days", 1),
}
_DETAILS = {
    "channel_split": {
        "combined_gap": ("Combined sales growth gap vs peers", "percentage points", 100),
    },
    "before_after": {
        "pre_event": ("Pre-opening sales growth gap", "percentage points", 100),
    },
    "stock_history": {
        "selected_own_oos_change": ("Stockout-day change vs own baseline", "days", 1),
        "remaining_sales_gap": ("Other category sales growth gap vs peers", "percentage points", 100),
    },
}
_CATEGORY_METRICS = {
    "own_oos_change": ("stockout-day change vs own baseline", "days", 1),
    "oos_change": ("stockout-day change vs peers", "days", 1),
    "sales_gap": ("sales growth gap vs peers", "percentage points", 100),
}
_FIELDS = ("estimate", "low", "high")
_SUFFIXES = ("", " lower bound", " upper bound")
_REFERENCE = re.compile(r"(?<![\w-])(?:[SC]\d+|\d{4}-W\d{2})(?![\w%])")
_SENTENCES = re.compile(r"(?<=[.!?])\s+")
_NUMBER_WORD = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
    r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion)\b",
    re.IGNORECASE,
)
_NUMERIC_UNITS = re.compile(
    r"\b(?:percent(?:age)?|ringgit|sen|orders?|days?|weeks?|stores?|observations?)\b|%",
    re.IGNORECASE,
)


def _metrics(call: ToolEnvelope):
    if primary := _METRICS.get(call.tool):
        yield primary, {"estimate": call.estimate, "low": call.low, "high": call.high}
    for key, metric in _DETAILS.get(call.tool, {}).items():
        if isinstance(values := call.details.get(key), Mapping):
            yield metric, values
    if call.tool == "stock_history" and isinstance(categories := call.details.get("categories"), Mapping):
        for category in CATEGORIES:
            if isinstance(values := categories.get(category), Mapping):
                for key, (label, unit, scale) in _CATEGORY_METRICS.items():
                    if isinstance(interval := values.get(key), Mapping):
                        yield (f"Category {category} {label}", unit, scale), interval


def _numeric(value: object) -> TypeGuard[int | float]:
    return type(value) in {int, float} and isfinite(value)


def evidence_sentences(calls: Iterable[ToolEnvelope]) -> set[str]:
    """Render approved numeric facts with their exact metric and unit."""
    sentences = set()
    for call in calls:
        for (label, unit, scale), interval in _metrics(call):
            for field, suffix in zip(_FIELDS, _SUFFIXES):
                value = interval.get(field)
                if _numeric(value):
                    number = Decimal(str(value))
                    with localcontext() as context:
                        context.prec = max(context.prec, number.adjusted() + len(str(scale)) + 3)
                        shown = (number * scale).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                    sentences.add(f"{label}{suffix}: {shown} {unit}.")
    return sentences


def evidence_references(calls: Iterable[ToolEnvelope]) -> set[str]:
    """Allow logged store IDs, rival IDs and ISO weeks as identifiers."""
    references = set()
    for call in calls:
        for key in ("store_id", "store"):
            if isinstance(store := call.inputs.get(key), str):
                references.add(store)
        if call.window:
            references.update((call.window.start, call.window.end))
        if call.tool == "nearby_competitors":
            for competitor in call.details.get("competitors", ()):
                if isinstance(competitor, Mapping):
                    references.update(
                        value for key in ("competitor_id", "open_week")
                        if isinstance(value := competitor.get(key), str)
                    )
    return references


def validate_text(label: str, text: str, allowed: set[str], references: set[str]) -> None:
    for sentence in _SENTENCES.split(text.strip()):
        prose = _REFERENCE.sub(
            lambda match: "" if match.group() in references else match.group(), sentence
        )
        numeric = any(character.isdecimal() for character in prose) or (
            _NUMBER_WORD.search(prose) and _NUMERIC_UNITS.search(prose)
        )
        if numeric and sentence not in allowed:
            raise EvidenceError(f"{label} contains an unsupported numeric statement: {sentence}")


def validate_finding_numbers(finding: Finding, calls: Sequence[ToolEnvelope]) -> None:
    allowed, references = evidence_sentences(calls), evidence_references(calls)
    validate_text("finding claim", finding.claim, allowed, references)
    for text in (*finding.evidence_for, *finding.evidence_against):
        validate_text("finding evidence", text, allowed, references)

    displayed = (finding.effect, finding.low, finding.high)
    if any(value is not None for value in displayed) and not any(
        all(
            value is None or (_numeric(interval.get(field)) and interval[field] == value)
            for field, value in zip(_FIELDS, displayed)
        )
        for call in calls
        for _, interval in _metrics(call)
    ):
        raise EvidenceError("finding estimate and bounds must match one cited tool interval")
