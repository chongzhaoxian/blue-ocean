"""Compare catchment online orders and combined sales against peer stores."""

from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from pyproj import Transformer

from config.constants import RADIUS_KM, SCAN_WEEKS
from tools._envelope import ToolEnvelope, Window
from tools._review_interval import review_interval
from tools.compare_with_peers import growth_gaps, peers, trailing_window
from tools.data_check import read_clean_sales


def _credit_cells(connection: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    stores = connection.execute("SELECT store_id, lat, lon FROM syn_stores ORDER BY store_id")
    store_locations = stores.fetchdf()
    cells = connection.execute("SELECT cell_id, lat, lon FROM pub_cells ORDER BY cell_id").fetchdf()

    project = Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
    store_x, store_y = project.transform(
        store_locations["lon"].to_numpy(), store_locations["lat"].to_numpy()
    )
    cell_x, cell_y = project.transform(cells["lon"].to_numpy(), cells["lat"].to_numpy())
    distances_km = np.hypot(
        cell_x[:, None] - store_x[None, :], cell_y[:, None] - store_y[None, :]
    ) / 1000
    # Store IDs are sorted, so the first minimum also breaks exact ties.
    nearest = distances_km.argmin(axis=1)
    cells["store_id"] = store_locations["store_id"].to_numpy()[nearest]
    within_radius = distances_km[np.arange(len(cells)), nearest] <= RADIUS_KM
    return cells.loc[within_radius]


def _online_weeks(credited: pd.DataFrame, cells: pd.DataFrame) -> pd.DataFrame:
    measures = ["orders", "value_rm"]
    groups = credited.groupby(["week_start", "store_id"])
    totals = groups[measures].sum(min_count=1)
    expected = totals.index.get_level_values("store_id").map(cells.groupby("store_id").size())
    complete = groups[measures].count().eq(expected, axis=0)
    return totals.where(complete)


def _map_totals(
    credited: pd.DataFrame, cells: pd.DataFrame, store_id: str, window: Window
) -> tuple[list[dict], list[dict]]:
    start, end = (pd.Timestamp(date.fromisoformat(f"{window[key]}-1")) for key in ("start", "end"))
    iso_year = end.isocalendar().year
    year_start = pd.Timestamp(date.fromisocalendar(iso_year, 1, 1))
    columns = ["cell_id", "lat", "lon", "week_start", "orders", "value_rm"]
    dated = credited.loc[
        credited["store_id"].eq(store_id) & credited["week_start"].between(year_start, end),
        columns,
    ].dropna(subset=["orders", "value_rm"]).sort_values(["cell_id", "week_start"])
    current = dated.loc[dated["week_start"].ge(start)]
    totals = current.groupby(["cell_id", "lat", "lon"]).agg(
        orders=("orders", "sum"),
        value_rm=("value_rm", "sum"),
        n=("week_start", "nunique"),
    ).reset_index()
    locations = ["cell_id", "lat", "lon"]
    assigned = cells.loc[cells["store_id"].eq(store_id), locations]
    totals = assigned.merge(totals, on=locations, how="left", validate="one_to_one")
    totals["n"] = totals["n"].fillna(0).astype(int)
    totals["complete"] = totals["n"] == SCAN_WEEKS
    totals = totals.astype(object).where(totals.notna(), None)
    dated["week"] = dated.pop("week_start").dt.strftime("%G-W%V")
    return totals.to_dict("records"), dated.to_dict("records")


def channel_split(
    world_path: str | Path, store_id: str, *, call_id: str
) -> ToolEnvelope:
    """Return reviewer intervals for online order growth and combined RM sales.

    Takes a world path, store ID and caller-supplied call ID. The envelope's
    details include credited scan-window totals with coverage and dated totals
    for the as-of ISO year. The intervals use the same paired weeks.
    Covered by test_channel_split_credits_each_cell_to_one_store_and_reconciles_sales.
    """
    window = trailing_window(SCAN_WEEKS)
    with duckdb.connect(str(world_path), read_only=True) as connection:
        peer_ids = peers(connection, store_id)
        cells = _credit_cells(connection)
        online = connection.execute(
            "SELECT cell_id, week_start, orders, value_rm FROM syn_online"
        ).fetchdf()
        sales = read_clean_sales(connection)

    credited = online.merge(cells, on="cell_id", validate="many_to_one")
    weekly = _online_weeks(credited, cells)
    online_orders = weekly["orders"].unstack("store_id").sort_index()
    in_store_rm = (
        sales.groupby(["week_start", "store_id"])["value_rm"].sum(min_count=1).unstack("store_id")
    )
    online_rm = weekly["value_rm"].unstack("store_id").reindex_like(in_store_rm)
    # A store with no assigned cells has no credited online value. Missing
    # data for an assigned cell instead leaves the combined observation unknown.
    no_cells = in_store_rm.columns.difference(cells["store_id"])
    online_rm.loc[:, no_cells] = 0
    combined_rm = in_store_rm + online_rm

    order_gaps = growth_gaps(online_orders, store_id, peer_ids, aligned=True)
    sales_gaps = growth_gaps(combined_rm, store_id, peer_ids, aligned=True)
    comparable = pd.concat({"orders": order_gaps, "sales": sales_gaps}, axis=1).dropna()
    online_growth = review_interval(comparable["orders"], window)
    combined_gap = review_interval(comparable["sales"], window)
    cell_totals, cell_weeks = _map_totals(credited, cells, store_id, window)
    return {
        "call_id": call_id,
        "tool": "channel_split",
        "inputs": {"store_id": store_id},
        **online_growth,
        "window": window,
        "details": {
            "combined_gap": combined_gap,
            "cell_totals": cell_totals,
            "cell_weeks": cell_weeks,
        },
    }
