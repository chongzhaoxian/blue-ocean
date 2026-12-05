"""Measure the holiday-aligned sales gap around a competitor opening."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from statistics import NormalDist
from typing import TYPE_CHECKING, TypedDict

import duckdb
import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS

from config.constants import AS_OF_WEEK, FIRST_WEEK, HAC_LAGS, RADIUS_KM, REVIEW_CONF, STEP_WEEKS
from tools._rivals import rival_distances

if TYPE_CHECKING:
    from tools._envelope import ToolEnvelope


class _Interval(TypedDict):
    estimate: float | None
    low: float | None
    high: float | None
    n: int


def _iso_week(monday: date) -> str:
    year, week, _ = monday.isocalendar()
    return f"{year:04d}-W{week:02d}"


def _event_monday(week: str) -> date:
    monday = date.fromisoformat(f"{week}-1")
    if week != _iso_week(monday):
        raise ValueError(f"Use an ISO week of the form YYYY-Www, received {week!r}")
    return monday


def _hac_interval(
    values: np.ndarray, eligible: np.ndarray, post: np.ndarray | None = None
) -> _Interval:
    observed = eligible & np.isfinite(values)
    n = int(observed.sum())
    unavailable = {"estimate": None, "low": None, "high": None, "n": n}
    if np.any(eligible & ~observed) or n < 2:
        return unavailable

    if post is None:
        estimate = float(values[observed].mean())
        design = observed.astype(float)
    else:
        before, after = observed & ~post, observed & post
        if before.sum() < 2 or after.sum() < 2:
            return unavailable
        estimate = float(values[after].mean() - values[before].mean())
        design = np.column_stack([observed, after]).astype(float)

    # Excluded weeks contribute no observations and keep their weekly lag slots.
    result = OLS(np.where(observed, values, 0), design).fit(
        cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS}
    )
    critical_value = NormalDist().inv_cdf((1 + REVIEW_CONF) / 2)
    margin = float(result.bse[-1]) * critical_value
    return {"estimate": estimate, "low": estimate - margin, "high": estimate + margin, "n": n}


def before_after(
    world_path: str | Path,
    store_id: str,
    event_week: str,
    placebo: bool = False,
    *,
    call_id: str,
) -> ToolEnvelope:
    """Return the opening step, pre-event level, and optional peer placebo steps.

    Read store and event inputs from the world opened read-only. The opening week
    starts the post-event window. Covered by tests/stats/test_before_after.py.
    """
    # D1 provides the shared weekly gaps and peer selection.
    from tools.compare_with_peers import comparison_calendar, peers, weekly_gaps

    event = pd.Timestamp(_event_monday(event_week))
    weeks = pd.date_range(
        event - pd.Timedelta(weeks=STEP_WEEKS), periods=2 * STEP_WEEKS, freq="W-MON"
    )
    observable = (weeks >= pd.Timestamp(_event_monday(FIRST_WEEK))) & (
        weeks <= pd.Timestamp(_event_monday(AS_OF_WEEK))
    )
    calendar = comparison_calendar(weeks, aligned=True)
    excluded = observable & ~weeks.isin(calendar)
    eligible = ~excluded
    post = np.asarray(weeks >= event)
    placebo_steps: list[float] = []

    with duckdb.connect(str(world_path), read_only=True) as connection:
        values = (
            weekly_gaps(connection, store_id, aligned=True)
            .reindex(weeks)
            .where(observable)
            .to_numpy(dtype=float, na_value=np.nan)
        )
        step = _hac_interval(values, eligible, post)
        pre_event = _hac_interval(values[~post], eligible[~post])
        if placebo and step["estimate"] is not None:
            for peer_id in sorted(peers(connection, store_id)):
                rivals = rival_distances(connection, peer_id)
                nearby_openings = rivals.loc[
                    rivals["distance_km"] <= RADIUS_KM, "open_week"
                ].dropna()
                if any(
                    weeks[0] <= pd.Timestamp(_event_monday(week)) <= weeks[-1]
                    for week in nearby_openings
                ):
                    continue
                peer_values = (
                    weekly_gaps(connection, peer_id, aligned=True)
                    .reindex(weeks)
                    .to_numpy(dtype=float, na_value=np.nan)
                )
                peer_step = _hac_interval(peer_values, eligible, post)["estimate"]
                if peer_step is not None:
                    placebo_steps.append(peer_step)

    return {
        "call_id": call_id,
        "tool": "before_after",
        "inputs": {"store_id": store_id, "event_week": event_week, "placebo": placebo},
        **step,
        "window": {"start": _iso_week(weeks[0]), "end": _iso_week(weeks[-1])},
        "details": {
            "pre_event": pre_event,
            "placebo_steps": placebo_steps,
            "missing_weeks": [_iso_week(week) for week in weeks[eligible & ~np.isfinite(values)]],
            "calendar_exclusions": [_iso_week(week) for week in weeks[excluded]],
        },
    }
