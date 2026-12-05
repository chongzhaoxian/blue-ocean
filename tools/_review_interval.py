"""Name the shared HAC summary fields for use in tool details."""

from typing import TypedDict

import pandas as pd

from config.constants import REVIEW_CONF
from tools._envelope import Window
from tools.compare_with_peers import summarize_gaps


class Interval(TypedDict):
    estimate: float | None
    low: float | None
    high: float | None
    n: int


def review_interval(gaps: pd.Series, window: Window) -> Interval:
    """Summarize weekly evidence with the frozen reviewer confidence level."""
    estimate, low, high, n = summarize_gaps(gaps, window, REVIEW_CONF)
    return {"estimate": estimate, "low": low, "high": high, "n": n}
