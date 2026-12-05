"""Read-only data-quality checks for the synthetic sales table."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

from tools._envelope import ToolEnvelope, Window

_STORE_WEEK = ["store_id", "week_start"]
_SALES_KEY = [*_STORE_WEEK, "category"]


@dataclass
class _SalesQuality:
    cleaned: pd.DataFrame
    duplicate_row_counts: pd.Series
    conflicts: pd.DataFrame


def _clean_sales(connection: duckdb.DuckDBPyConnection) -> _SalesQuality:
    sales = connection.execute("""
        SELECT store_id, week_start, category, units, value_rm
        FROM syn_sales
        ORDER BY store_id, week_start, category
    """).fetchdf()
    exact_copies = sales.duplicated()
    duplicate_row_counts = sales.loc[exact_copies].groupby(_STORE_WEEK).size()
    distinct_sales = sales.loc[~exact_copies]
    conflicting_rows = distinct_sales.duplicated(subset=_SALES_KEY, keep=False)
    conflicts = distinct_sales.loc[conflicting_rows, _STORE_WEEK].drop_duplicates()

    # Another category's sales cannot substitute for a disputed measurement.
    conflicted_weeks = pd.MultiIndex.from_frame(conflicts)
    observed_weeks = pd.MultiIndex.from_frame(distinct_sales[_STORE_WEEK])
    cleaned = distinct_sales.loc[~observed_weeks.isin(conflicted_weeks)].reset_index(drop=True)
    return _SalesQuality(cleaned, duplicate_row_counts, conflicts)


def read_clean_sales(connection: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Read category-level sales from an open world connection.

    Keep one exact copy of each measurement and omit conflicted store-weeks.
    Covered by test_duplicate_week_keeps_one_copy_per_category_without_mutating_world
    and test_conflicting_category_measurements_set_aside_the_whole_week.
    """
    return _clean_sales(connection).cleaned


def _iso_week(week_start: date) -> str:
    year, week, _ = week_start.isocalendar()
    return f"{year:04d}-W{week:02d}"


def data_check(world_path: str | Path, *, call_id: str) -> ToolEnvelope:
    """Check a world file and return its sales-quality envelope using the supplied call ID.

    Details identify duplicate rows removed and missing or conflicted store-weeks
    set aside. The tests in tests/stats/test_data_check.py exercise all three.
    """
    with duckdb.connect(str(world_path), read_only=True) as connection:
        quality = _clean_sales(connection)
        missing = connection.execute("""
            SELECT stores.store_id, calendar.week_start
            FROM syn_stores AS stores
            CROSS JOIN pub_calendar AS calendar
            WHERE (
                stores.opened IS NULL
                OR calendar.week_start >= date_trunc('week', CAST(stores.opened AS DATE))
            )
            AND NOT EXISTS (
                SELECT 1
                FROM syn_sales AS sales
                WHERE sales.store_id = stores.store_id
                  AND sales.week_start = calendar.week_start
            )
            ORDER BY stores.store_id, calendar.week_start
        """).fetchall()
        first, last = connection.execute("""
            SELECT min(week_start), max(week_start) FROM pub_calendar
        """).fetchall()[0]

    window: Window | None = None
    if first is not None and last is not None:
        window = {"start": _iso_week(first), "end": _iso_week(last)}

    return {
        "call_id": call_id,
        "tool": "data_check",
        "inputs": {},
        "estimate": None,
        "low": None,
        "high": None,
        "n": len(quality.cleaned[_STORE_WEEK].drop_duplicates()),
        "window": window,
        "details": {
            "duplicate_store_weeks": [
                {"store_id": store_id, "week": _iso_week(week_start), "removed_rows": int(count)}
                for (store_id, week_start), count in quality.duplicate_row_counts.items()
            ],
            "missing_store_weeks": [
                {"store_id": store_id, "week": _iso_week(week_start)}
                for store_id, week_start in missing
            ],
            "conflicting_store_weeks": [
                {"store_id": store_id, "week": _iso_week(week_start)}
                for store_id, week_start in quality.conflicts.itertuples(index=False, name=None)
            ],
        },
    }
