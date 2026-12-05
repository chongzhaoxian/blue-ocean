from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from config.constants import AS_OF_WEEK, EFFECT_MAIN, FIRST_WEEK, NAIVE_WEEKS, SCAN_WEEKS
from tools.compare_with_peers import choose_controls, compare_with_peers, peers, scan


@pytest.fixture
def scan_world(tmp_path: Path) -> Path:
    world = tmp_path / "scan.duckdb"
    first = date.fromisoformat(f"{FIRST_WEEK}-1")
    end = date.fromisoformat(f"{AS_OF_WEEK}-1")
    weeks = pd.date_range(first, end, freq="W-MON")
    sales = []
    stores = (
        ("treated", "city centre", 100.0),
        ("festive", "city centre", 110.0),
        ("close", "city centre", 102.0),
        ("far", "city centre", 150.0),
        ("clean", "city centre", 120.0),
        ("outside", "suburban", 101.0),
    )
    for store_id, _, base in stores:
        for week in weeks:
            sales_value = base
            if store_id == "treated" and week.date() >= end - timedelta(weeks=SCAN_WEEKS - 1):
                sales_value *= 1 + EFFECT_MAIN
            if week.date() in {
                date(2025, 10, 13),
                date(2025, 10, 20),
                date(2026, 10, 26),
            }:
                sales_value *= 1.6 if store_id == "festive" else 1.2
            sales.append((store_id, week.date(), "A", 1, sales_value))
    with duckdb.connect(str(world)) as connection:
        connection.execute(
            "CREATE TABLE syn_stores (store_id VARCHAR, area_type VARCHAR, opened DATE)"
        )
        connection.executemany(
            "INSERT INTO syn_stores VALUES (?, ?, ?)",
            [(store_id, area, first) for store_id, area, _ in stores],
        )
        connection.execute(
            "CREATE TABLE syn_sales (store_id VARCHAR, week_start DATE, "
            "category VARCHAR, units INTEGER, value_rm DOUBLE)"
        )
        connection.executemany("INSERT INTO syn_sales VALUES (?, ?, ?, ?, ?)", sales)
        connection.execute("CREATE TABLE pub_calendar (week_start DATE)")
        connection.executemany(
            "INSERT INTO pub_calendar VALUES (?)", [(week.date(),) for week in weeks]
        )
    return world


def test_peers_share_area_and_exclude_treated_store(scan_world: Path) -> None:
    with duckdb.connect(str(scan_world), read_only=True) as connection:
        assert peers(connection, "treated") == ("clean", "close", "far", "festive")
        assert peers(connection, "outside") == ()


def test_scan_finds_strong_slowdown_but_clears_festive_decoy(scan_world: Path) -> None:
    result = scan(scan_world, call_id="scan-test")
    rows = {row["store_id"]: row for row in result["details"]["stores"]}
    assert result["call_id"] == "scan-test"
    assert rows["treated"]["flagged"] is True
    assert rows["treated"]["aligned_gap"] == pytest.approx(EFFECT_MAIN)
    assert rows["festive"]["naive_gap"] < 0
    assert rows["festive"]["aligned_gap"] == pytest.approx(0)
    assert rows["festive"]["flagged"] is False
    assert rows["clean"]["flagged"] is False
    assert rows["outside"]["aligned_gap"] is None


def test_compare_with_peers_returns_the_requested_window(scan_world: Path) -> None:
    result = compare_with_peers(
        scan_world, "clean", NAIVE_WEEKS, aligned=True, call_id="comparison"
    )
    assert result["call_id"] == "comparison"
    assert result["window"] == {"start": "2026-W41", "end": AS_OF_WEEK}
    assert result["n"] == 2
    assert result["estimate"] == pytest.approx(0)


def test_controls_exclude_flagged_and_other_area_stores(scan_world: Path) -> None:
    assert choose_controls(scan_world, "close", count=2) == ("festive", "clean")


def test_holiday_baseline_is_used_only_for_the_matching_week() -> None:
    from tools.compare_with_peers import comparison_dates

    current = pd.to_datetime(["2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26"])
    eligible, baseline = comparison_dates(current, aligned=True)
    assert list(eligible) == list(pd.to_datetime(["2026-10-05", "2026-10-26"]))
    assert list(baseline) == list(pd.to_datetime(["2025-10-06", "2025-10-13"]))


def test_controls_require_sales_on_the_treated_baseline_weeks(scan_world: Path) -> None:
    with duckdb.connect(str(scan_world)) as connection:
        connection.execute(
            "DELETE FROM syn_sales WHERE store_id = 'festive' AND week_start = DATE '2025-01-06'"
        )
    assert choose_controls(scan_world, "close", count=3) == ("clean", "far")
