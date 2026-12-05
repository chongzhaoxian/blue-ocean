from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest

from config.constants import (
    AS_OF_WEEK,
    CATEGORIES,
    EFFECT_MAIN,
    FIRST_WEEK,
    ONLINE_RISE_S01,
    RADIUS_KM,
    SCAN_WEEKS,
    STOCK_S02,
)
from tools.channel_split import channel_split
from tools.nearby_competitors import nearby_competitors
from tools.stock_history import stock_history


@pytest.fixture
def stock_categories() -> tuple[str, str]:
    return STOCK_S02["categories"]


@pytest.fixture
def remaining_category(stock_categories: tuple[str, str]) -> str:
    return next(category for category in CATEGORIES if category not in stock_categories)


@pytest.fixture
def scan_start() -> date:
    return date.fromisoformat(f"{AS_OF_WEEK}-1") - timedelta(weeks=SCAN_WEEKS - 1)


@pytest.fixture
def cause_world(
    tmp_path: Path, scan_start: date, stock_categories: tuple[str, str], remaining_category: str
) -> Path:
    path = tmp_path / "world.duckdb"
    first = date.fromisoformat(f"{FIRST_WEEK}-1")
    last = date.fromisoformat(f"{AS_OF_WEEK}-1")
    weeks = [
        first + timedelta(weeks=index)
        for index in range((last - first).days // timedelta(weeks=1).days + 1)
    ]
    categories = (*stock_categories, remaining_category)
    stores = ("target", "peer")
    baseline_sales = 100
    baseline_online = -len(categories) * baseline_sales * EFFECT_MAIN / ONLINE_RISE_S01
    baseline_oos = STOCK_S02["baseline_oos_days"]
    planted_oos = STOCK_S02["planted_oos_days"]
    sales = []
    orders = []
    stock = []
    for week in weeks:
        for store_id in stores:
            affected = store_id == "target" and week >= scan_start
            online_growth = 1 + ONLINE_RISE_S01 if affected else 1
            orders.append(
                (f"{store_id}-cell", week, int(20 * online_growth), baseline_online * online_growth)
            )
            for category in categories:
                value_rm = baseline_sales * (1 + EFFECT_MAIN) if affected else baseline_sales
                sales.append((store_id, week, category, 10, value_rm))
                oos_days = planted_oos if affected and category in stock_categories else baseline_oos
                stock.append((store_id, week, category, oos_days))
        orders.append(("out-of-radius", week, 600, 1200))

    with duckdb.connect(str(path)) as connection:
        connection.execute("""
            CREATE TABLE syn_stores (store_id VARCHAR, lat DOUBLE, lon DOUBLE, area_type VARCHAR);
            CREATE TABLE syn_competitors (
                competitor_id VARCHAR, name VARCHAR, lat DOUBLE, lon DOUBLE, open_week VARCHAR
            );
            CREATE TABLE pub_cells (cell_id VARCHAR, lat DOUBLE, lon DOUBLE);
            CREATE TABLE syn_sales (
                store_id VARCHAR, week_start DATE, category VARCHAR, units INTEGER, value_rm DOUBLE
            );
            CREATE TABLE syn_online (
                cell_id VARCHAR, week_start DATE, orders INTEGER, value_rm DOUBLE
            );
            CREATE TABLE syn_stock (
                store_id VARCHAR, week_start DATE, category VARCHAR, out_of_stock_days DOUBLE
            );
        """)
        connection.executemany(
            "INSERT INTO syn_stores VALUES (?, ?, ?, ?)",
            [("target", 3.15, 101.70, "suburban"), ("peer", 3.15, 101.77, "suburban")],
        )
        connection.executemany(
            "INSERT INTO syn_competitors VALUES (?, ?, ?, ?, ?)",
            [
                ("near", "Rival A", 3.15, 101.71, AS_OF_WEEK),
                ("far", "Rival B", 3.15, 101.80, AS_OF_WEEK),
            ],
        )
        # Both named cells sit within radius of both stores. Nearest store wins.
        connection.executemany(
            "INSERT INTO pub_cells VALUES (?, ?, ?)",
            [
                ("target-cell", 3.15, 101.73),
                ("peer-cell", 3.15, 101.74),
                ("out-of-radius", 3.15, 102.0),
            ],
        )
        connection.executemany("INSERT INTO syn_sales VALUES (?, ?, ?, ?, ?)", sales)
        connection.executemany("INSERT INTO syn_online VALUES (?, ?, ?, ?)", orders)
        connection.executemany("INSERT INTO syn_stock VALUES (?, ?, ?, ?)", stock)
    return path


def test_nearby_competitors_excludes_points_outside_radius(cause_world: Path) -> None:
    result = nearby_competitors(cause_world, "target", call_id="nearby")
    assert result["call_id"] == "nearby"
    assert result["n"] == 1
    [competitor] = result["details"]["competitors"]
    assert competitor["competitor_id"] == "near"
    assert competitor["name"] == "Rival A"
    assert competitor["open_week"] == AS_OF_WEEK
    assert 0 < competitor["distance_km"] < RADIUS_KM


def test_channel_split_credits_each_cell_to_one_store_and_reconciles_sales(
    cause_world: Path,
) -> None:
    result = channel_split(cause_world, "target", call_id="online")
    assert result["call_id"] == "online"
    assert result["low"] > 0
    assert result["estimate"] == pytest.approx(ONLINE_RISE_S01)
    combined = result["details"]["combined_gap"]
    assert combined["low"] <= 0 <= combined["high"]
    [cell] = result["details"]["cell_totals"]
    assert cell["cell_id"] == "target-cell"
    assert cell["orders"] == 20 * (1 + ONLINE_RISE_S01) * SCAN_WEEKS
    assert cell["lat"] == 3.15
    assert cell["lon"] == 101.73


def test_stock_history_finds_rise_in_selected_categories_only(
    cause_world: Path, scan_start: date, stock_categories: tuple[str, str], remaining_category: str
) -> None:
    with duckdb.connect(str(cause_world)) as connection:
        connection.execute(
            "UPDATE syn_sales SET value_rm = 100 WHERE store_id = 'target' "
            "AND week_start >= ? AND category = ?",
            [scan_start, remaining_category],
        )

    result = stock_history(cause_world, "target", stock_categories, call_id="stock")
    assert result["call_id"] == "stock"
    categories = result["details"]["categories"]
    for category in stock_categories:
        details = categories[category]
        assert details["own_oos_change"]["low"] > 0
        assert details["oos_change"]["low"] > 0
        assert details["sales_gap"]["high"] < 0
    unaffected = categories[remaining_category]["oos_change"]
    assert unaffected["low"] <= 0 <= unaffected["high"]
    remaining = result["details"]["remaining_sales_gap"]
    assert remaining["low"] <= 0 <= remaining["high"]


def test_stock_history_has_no_remaining_gap_when_all_categories_are_selected(
    cause_world: Path, stock_categories: tuple[str, str], remaining_category: str
) -> None:
    result = stock_history(
        cause_world, "target", (*stock_categories, remaining_category), call_id="all"
    )
    assert result["details"]["remaining_sales_gap"]["estimate"] is None


def test_online_and_combined_intervals_use_the_same_weeks(
    cause_world: Path, scan_start: date
) -> None:
    last = date.fromisoformat(f"{AS_OF_WEEK}-1")
    ordinary = last - timedelta(weeks=3)
    with duckdb.connect(str(cause_world)) as connection:
        connection.execute(
            "DELETE FROM syn_sales WHERE store_id = 'target' AND week_start >= ? "
            "AND week_start NOT IN (?, ?)",
            [scan_start, ordinary, last],
        )
        connection.execute(
            "UPDATE syn_sales SET value_rm = 100 WHERE store_id = 'target' "
            "AND week_start IN (?, ?)",
            [ordinary, last],
        )
        connection.execute(
            "UPDATE syn_online SET orders = 20, value_rm = value_rm / ? "
            "WHERE cell_id = 'target-cell' AND week_start IN (?, ?)",
            [1 + ONLINE_RISE_S01, ordinary, last],
        )
    result = channel_split(cause_world, "target", call_id="overlapping")
    assert result["n"] == 2
    assert result["details"]["combined_gap"]["n"] == result["n"]
    assert result["low"] == pytest.approx(0)


def test_channel_keeps_dated_current_year_cell_totals(
    cause_world: Path, scan_start: date
) -> None:
    last = date.fromisoformat(f"{AS_OF_WEEK}-1")
    with duckdb.connect(str(cause_world)) as connection:
        connection.execute(
            "DELETE FROM syn_online WHERE cell_id = 'target-cell' AND week_start = ?", [last]
        )
    result = channel_split(cause_world, "target", call_id="cell-time-series")
    [aggregate] = result["details"]["cell_totals"]
    assert aggregate["n"] == SCAN_WEEKS - 1
    assert aggregate["complete"] is False
    dated = {row["week"]: row["orders"] for row in result["details"]["cell_weeks"]}
    assert dated[scan_start.strftime("%G-W%V")] > dated[
        (scan_start - timedelta(weeks=1)).strftime("%G-W%V")
    ]
    assert AS_OF_WEEK not in dated


def test_allocated_cell_with_no_observations_has_unavailable_totals(cause_world: Path) -> None:
    with duckdb.connect(str(cause_world)) as connection:
        connection.execute("INSERT INTO pub_cells VALUES ('unobserved', 3.15, 101.70)")
    result = channel_split(cause_world, "target", call_id="missing-cell")
    by_id = {cell["cell_id"]: cell for cell in result["details"]["cell_totals"]}
    missing = by_id["unobserved"]
    assert missing["n"] == 0
    assert missing["orders"] is None
    assert missing["value_rm"] is None
    assert missing["complete"] is False
