"""Compare category stockouts and sales with prior-year weeks and peers."""

from pathlib import Path
from typing import Literal

import duckdb
import pandas as pd

from config.constants import SCAN_WEEKS
from tools._envelope import ToolEnvelope, Window
from tools._review_interval import Interval, review_interval
from tools.compare_with_peers import comparison_dates, growth_gaps, peers, trailing_window
from tools.data_check import read_clean_sales


def _weekly_values(
    values: pd.DataFrame,
    categories: tuple[str, ...],
    metric: str,
    aggregate: Literal["sum", "mean"],
) -> pd.DataFrame:
    groups = values.loc[values["category"].isin(categories)].groupby(
        ["week_start", "store_id"]
    )[metric]
    # If any selected category is absent, the selected group has no observation.
    complete = groups.count().eq(len(categories))
    return groups.agg(aggregate).where(complete).unstack("store_id").sort_index()


def _stockout_intervals(
    weekly_days: pd.DataFrame, store_id: str, peer_ids: tuple[str, ...], window: Window
) -> tuple[Interval, Interval]:
    current, baseline = comparison_dates(weekly_days.index, aligned=False)
    prior_days = weekly_days.reindex(baseline).set_axis(current)
    change = weekly_days.reindex(current) - prior_days
    own = change.reindex(columns=[store_id])[store_id]
    peer_median = change.reindex(columns=list(peer_ids)).median(axis="columns")
    return review_interval(own, window), review_interval(own - peer_median, window)


def stock_history(
    world_path: str | Path,
    store_id: str,
    categories: tuple[str, ...] | None = None,
    *,
    call_id: str,
) -> ToolEnvelope:
    """Return stockout changes and sales gaps by category from a read-only world.

    Takes a store, optional named categories and caller-supplied call ID.
    Details distinguish changes against the store's own prior-year levels
    from changes net of peers and give the sales gap outside named categories.
    Covered by test_stock_history_finds_rise_in_selected_categories_only.
    """
    window = trailing_window(SCAN_WEEKS)
    with duckdb.connect(str(world_path), read_only=True) as connection:
        peer_ids = peers(connection, store_id)
        stock = connection.execute(
            "SELECT store_id, week_start, category, out_of_stock_days FROM syn_stock"
        ).fetchdf()
        sales = read_clean_sales(connection)

    available = tuple(sorted(set(stock["category"]) | set(sales["category"])))
    selected = available if categories is None else tuple(dict.fromkeys(categories))
    category_details = {}
    for category in available:
        weekly_days = _weekly_values(stock, (category,), "out_of_stock_days", "mean")
        own_change, peer_net_change = _stockout_intervals(weekly_days, store_id, peer_ids, window)
        weekly_sales = _weekly_values(sales, (category,), "value_rm", "sum")
        category_details[category] = {
            "own_oos_change": own_change,
            "oos_change": peer_net_change,
            "sales_gap": review_interval(
                growth_gaps(weekly_sales, store_id, peer_ids, aligned=True), window
            ),
        }

    selected_days = _weekly_values(stock, selected, "out_of_stock_days", "mean")
    selected_own, selected_net = _stockout_intervals(selected_days, store_id, peer_ids, window)
    remaining = tuple(category for category in available if category not in selected)
    other_sales = _weekly_values(sales, remaining, "value_rm", "sum")
    remaining_gap = review_interval(
        growth_gaps(other_sales, store_id, peer_ids, aligned=True), window
    )
    return {
        "call_id": call_id,
        "tool": "stock_history",
        "inputs": {"store_id": store_id, "categories": list(selected) if categories is not None else None},
        **selected_net,
        "window": window,
        "details": {
            "categories": category_details,
            "selected_own_oos_change": selected_own,
            "selected_oos_change": selected_net,
            "remaining_sales_gap": remaining_gap,
        },
    }
