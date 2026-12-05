"""Compare weekly in-store sales against similar stores in a read-only world."""

from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS

from config.constants import (
    AS_OF_WEEK,
    FESTIVE_UPLIFT,
    HAC_LAGS,
    HOLIDAY_DATES,
    NAIVE_WEEKS,
    REVIEW_CONF,
    SCAN_CONF,
    SCAN_GAP_MIN,
    SCAN_WEEKS,
)
from tools._envelope import ToolEnvelope, Window
from tools.data_check import read_clean_sales


def _monday(iso_week: str) -> date:
    return date.fromisoformat(f"{iso_week}-1")


def _iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year:04d}-W{week:02d}"


def trailing_window(weeks: int) -> Window:
    """Return the inclusive ISO bounds of a window ending at AS_OF_WEEK."""
    if weeks < 1:
        raise ValueError("window must contain at least one week")
    start = _monday(AS_OF_WEEK) - timedelta(weeks=weeks - 1)
    return {"start": _iso_week(start), "end": AS_OF_WEEK}


def _weekly_sales(connection: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    sales = read_clean_sales(connection)
    totals = sales.groupby(["week_start", "store_id"])["value_rm"].sum(min_count=1)
    return totals.unstack("store_id").sort_index()


def _areas(connection: duckdb.DuckDBPyConnection) -> dict[str, str]:
    return dict(connection.execute("SELECT store_id, area_type FROM syn_stores").fetchall())


def _peer_ids(areas: dict[str, str], store_id: str) -> tuple[str, ...]:
    area = areas[store_id]
    return tuple(sorted(peer for peer, kind in areas.items() if peer != store_id and kind == area))


def peers(connection: duckdb.DuckDBPyConnection, store_id: str) -> tuple[str, ...]:
    """Return sorted IDs of all other stores with the same area type.

    Covered by test_peers_share_area_and_exclude_treated_store.
    """
    return _peer_ids(_areas(connection), store_id)


def _festive_weeks() -> tuple[dict[date, tuple[str, int]], dict[tuple[str, int], date]]:
    festive: dict[date, tuple[str, int]] = {}
    holiday_mondays: dict[tuple[str, int], date] = {}
    for holiday, dates in HOLIDAY_DATES.items():
        for day in dates:
            monday = day - timedelta(days=day.weekday())
            holiday_mondays[holiday, monday.isocalendar().year] = monday
            for offset in range(-FESTIVE_UPLIFT["weeks_before"], 1):
                festive[monday + timedelta(weeks=offset)] = (holiday, offset)
    return festive, holiday_mondays


def comparison_dates(
    weeks: pd.DatetimeIndex, *, aligned: bool
) -> tuple[pd.DatetimeIndex, pd.DatetimeIndex]:
    """Return eligible current Mondays paired with their prior-year Mondays."""
    festive, holiday_mondays = _festive_weeks()
    current: list[date] = []
    baseline: list[date] = []
    as_of = _monday(AS_OF_WEEK)
    for timestamp in weeks:
        monday = timestamp.date()
        if monday > as_of:
            continue
        year, week, _ = monday.isocalendar()
        if aligned and monday in festive:
            holiday, offset = festive[monday]
            previous = holiday_mondays.get((holiday, year - 1))
            if previous is None:
                continue
            prior = previous + timedelta(weeks=offset)
        else:
            try:
                prior = date.fromisocalendar(year - 1, week, 1)
            except ValueError:  # An ISO week 53 can have no week-53 baseline.
                continue
            if aligned and prior in festive:
                # A holiday baseline is reserved for its matching holiday, even
                # when the current year's holiday falls beyond the as-of week.
                continue
        current.append(monday)
        baseline.append(prior)

    return pd.DatetimeIndex(current), pd.DatetimeIndex(baseline)


def comparison_calendar(weeks: pd.DatetimeIndex, *, aligned: bool) -> pd.DatetimeIndex:
    """Return Mondays eligible for YoY comparison regardless of sales coverage."""
    return comparison_dates(weeks, aligned=aligned)[0]


def _growth(sales: pd.DataFrame, *, aligned: bool) -> pd.DataFrame:
    current_index, baseline = comparison_dates(sales.index, aligned=aligned)
    denominators = sales.reindex(baseline).set_axis(current_index)
    return sales.reindex(current_index).div(denominators.where(denominators > 0)) - 1


def _gaps(
    growth: pd.DataFrame, store_id: str, peer_ids: tuple[str, ...]
) -> pd.Series:
    own_growth = growth.reindex(columns=[store_id])[store_id]
    peer_growth = growth.reindex(columns=list(peer_ids)).median(axis="columns")
    return own_growth - peer_growth


def growth_gaps(
    values: pd.DataFrame, store_id: str, peer_ids: tuple[str, ...], *, aligned: bool
) -> pd.Series:
    """Calculate YoY peer gaps from a Monday-indexed table of store values."""
    return _gaps(_growth(values, aligned=aligned), store_id, peer_ids)


def weekly_gaps(
    connection: duckdb.DuckDBPyConnection, store_id: str, *, aligned: bool
) -> pd.Series:
    """Return the weekly YoY growth gap to median peers, indexed by Monday.

    Absent sales or peer baselines produce no usable pair. The scan tests
    exercise both the aligned and same-ISO-week versions.
    """
    return growth_gaps(
        _weekly_sales(connection), store_id, peers(connection, store_id), aligned=aligned
    )


def summarize_gaps(
    gaps: pd.Series, window: Window, confidence: float
) -> tuple[float | None, float | None, float | None, int]:
    """Estimate the mean and HAC interval on the requested weekly calendar."""
    start, end = (pd.Timestamp(_monday(window[key])) for key in ("start", "end"))
    values = gaps.reindex(pd.date_range(start, end, freq="W-MON")).to_numpy(dtype=float)
    observed = np.isfinite(values)
    valid_values = values[observed]
    n = len(valid_values)
    if n == 0:
        return None, None, None, n
    estimate = float(valid_values.mean())
    if n == 1:
        return estimate, None, None, n
    if np.all(valid_values == valid_values[0]):
        return estimate, estimate, estimate, n

    # Zero design rows preserve calendar lag distances without contributing observations.
    fit = OLS(np.where(observed, values, 0), observed.astype(float)).fit(
        cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS}
    )
    low, high = fit.conf_int(alpha=1 - confidence)[0]
    return estimate, float(low), float(high), n


def compare_with_peers(
    world_path: str | Path,
    store_id: str,
    window: int = SCAN_WEEKS,
    *,
    aligned: bool = True,
    call_id: str,
) -> ToolEnvelope:
    """Return the average weekly gap and reviewer HAC interval for a trailing window.

    Takes a read-only world, store ID, number of weeks and caller-supplied call ID.
    Covered by test_compare_with_peers_returns_the_requested_window.
    """
    weeks = trailing_window(window)
    with duckdb.connect(str(world_path), read_only=True) as connection:
        estimate, low, high, n = summarize_gaps(
            weekly_gaps(connection, store_id, aligned=aligned), weeks, REVIEW_CONF
        )
    return {
        "call_id": call_id,
        "tool": "compare_with_peers",
        "inputs": {"store_id": store_id, "window": window, "aligned": aligned},
        "estimate": estimate,
        "low": low,
        "high": high,
        "n": n,
        "window": weeks,
        "details": {},
    }


def _scan_stores(sales: pd.DataFrame, areas: dict[str, str]) -> list[dict]:
    naive_growth = _growth(sales, aligned=False)
    aligned_growth = _growth(sales, aligned=True)
    naive_window, scan_window = trailing_window(NAIVE_WEEKS), trailing_window(SCAN_WEEKS)
    rows = []
    for store_id in sorted(areas):
        peer_ids = _peer_ids(areas, store_id)
        naive, _, _, _ = summarize_gaps(
            _gaps(naive_growth, store_id, peer_ids), naive_window, SCAN_CONF
        )
        aligned, low, high, n = summarize_gaps(
            _gaps(aligned_growth, store_id, peer_ids), scan_window, SCAN_CONF
        )
        rows.append({
            "store_id": store_id,
            "naive_gap": naive,
            "aligned_gap": aligned,
            "low": low,
            "high": high,
            "n": n,
            "flagged": aligned is not None and aligned <= SCAN_GAP_MIN
            and high is not None and high < 0,
        })
    return rows


def scan(world_path: str | Path, *, call_id: str) -> ToolEnvelope:
    """Return the naive gap, aligned gap, and frozen scan decision for every store.

    Takes a read-only world and caller-supplied call ID. Covered by
    test_scan_finds_strong_slowdown_but_clears_festive_decoy.
    """
    with duckdb.connect(str(world_path), read_only=True) as connection:
        rows = _scan_stores(_weekly_sales(connection), _areas(connection))
    return {
        "call_id": call_id,
        "tool": "scan",
        "inputs": {},
        "estimate": None,
        "low": None,
        "high": None,
        "n": len(rows),
        "window": trailing_window(SCAN_WEEKS),
        "details": {"stores": rows},
    }


def choose_controls(world_path: str | Path, store_id: str, *, count: int) -> tuple[str, ...]:
    """Rank unflagged peers by mean weekly sales distance in the prior ISO year.

    The caller specifies the number of controls. Each peer must have sales for
    the same baseline Mondays used for the treated store. Covered by
    test_controls_exclude_flagged_and_other_area_stores.
    """
    if count < 0:
        raise ValueError("control count must be nonnegative")
    with duckdb.connect(str(world_path), read_only=True) as connection:
        sales, areas = _weekly_sales(connection), _areas(connection)
    candidates = set(_peer_ids(areas, store_id))
    unflagged = [
        row["store_id"] for row in _scan_stores(sales, areas)
        if row["store_id"] in candidates and row["aligned_gap"] is not None
        and row["high"] is not None and not row["flagged"]
    ]
    prior_year = _monday(AS_OF_WEEK).isocalendar().year - 1
    baseline = sales.loc[sales.index.isocalendar().year == prior_year]
    if store_id not in baseline:
        return ()
    treated_sales = baseline[store_id].dropna()
    comparable = baseline.reindex(index=treated_sales.index, columns=unflagged).dropna(
        axis="columns"
    )
    distances = comparable.sub(treated_sales, axis=0).abs().mean()
    ranked = sorted((distance, peer) for peer, distance in distances.dropna().items())
    return tuple(peer for _, peer in ranked[:count])
