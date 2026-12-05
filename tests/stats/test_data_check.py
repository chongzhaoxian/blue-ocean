from datetime import date
from pathlib import Path

import duckdb
import pytest

from tools.data_check import data_check, read_clean_sales

FIRST_MONDAY = date(2025, 12, 29)
SECOND_MONDAY = date(2026, 1, 5)
WEEKS = (FIRST_MONDAY, SECOND_MONDAY)
STORE = "S01"
OTHER_STORE = "S02"


@pytest.fixture
def world_path(tmp_path: Path) -> Path:
    path = tmp_path / "world.duckdb"
    with duckdb.connect(str(path)) as connection:
        connection.execute("CREATE TABLE pub_calendar (week_start DATE)")
        connection.executemany("INSERT INTO pub_calendar VALUES (?)", [(week,) for week in WEEKS])
        connection.execute("CREATE TABLE syn_stores (store_id VARCHAR, opened DATE)")
        connection.execute("INSERT INTO syn_stores VALUES (?, ?)", [STORE, FIRST_MONDAY])
        connection.execute("""
            CREATE TABLE syn_sales (
                store_id VARCHAR, week_start DATE, category VARCHAR, units INTEGER, value_rm DECIMAL(12, 2)
            )
        """)
        connection.executemany(
            "INSERT INTO syn_sales VALUES (?, ?, ?, ?, ?)",
            [(STORE, week, category, 2, 10) for week in WEEKS for category in ("A", "B")],
        )
    return path


def test_duplicate_week_keeps_one_copy_per_category_without_mutating_world(world_path: Path) -> None:
    with duckdb.connect(str(world_path)) as connection:
        connection.execute(
            "INSERT INTO syn_sales SELECT * FROM syn_sales WHERE week_start = ?", [SECOND_MONDAY]
        )
    original = world_path.read_bytes()

    result = data_check(world_path, call_id="duplicate-check")
    with duckdb.connect(str(world_path), read_only=True) as connection:
        sales = read_clean_sales(connection)

    assert result["call_id"] == "duplicate-check"
    assert result["tool"] == "data_check"
    assert result["n"] == 2
    assert result["window"] == {"start": "2026-W01", "end": "2026-W02"}
    assert result["details"] == {
        "duplicate_store_weeks": [
            {"store_id": STORE, "week": "2026-W02", "removed_rows": 2},
        ],
        "missing_store_weeks": [],
        "conflicting_store_weeks": [],
    }
    assert sales["category"].tolist() == ["A", "B", "A", "B"]
    assert sales["value_rm"].sum() == 40
    assert world_path.read_bytes() == original


def test_clean_world_reports_no_changes(world_path: Path) -> None:
    result = data_check(world_path, call_id="clean-check")

    assert result["n"] == 2
    assert result["details"] == {
        "duplicate_store_weeks": [],
        "missing_store_weeks": [],
        "conflicting_store_weeks": [],
    }


def test_missing_week_is_set_aside_and_weeks_before_opening_are_ignored(world_path: Path) -> None:
    with duckdb.connect(str(world_path)) as connection:
        connection.execute("DELETE FROM syn_sales WHERE week_start = ?", [SECOND_MONDAY])
        connection.execute("INSERT INTO syn_stores VALUES (?, ?)", [OTHER_STORE, date(2026, 1, 7)])
        connection.execute(
            "INSERT INTO syn_sales VALUES (?, ?, 'A', 2, 10), (?, ?, 'B', 2, 10)",
            [OTHER_STORE, SECOND_MONDAY, OTHER_STORE, SECOND_MONDAY],
        )

    result = data_check(world_path, call_id="missing-check")
    with duckdb.connect(str(world_path), read_only=True) as connection:
        sales = read_clean_sales(connection)

    assert result["n"] == 2
    assert result["details"]["missing_store_weeks"] == [{"store_id": STORE, "week": "2026-W02"}]
    assert result["details"]["conflicting_store_weeks"] == []
    assert set(sales["store_id"]) == {STORE, OTHER_STORE}
    assert len(sales) == 4


def test_conflicting_category_measurements_set_aside_the_whole_week(world_path: Path) -> None:
    with duckdb.connect(str(world_path)) as connection:
        connection.execute(
            "INSERT INTO syn_sales VALUES (?, ?, 'A', 50, 250)", [STORE, SECOND_MONDAY]
        )

    result = data_check(world_path, call_id="conflict-check")
    with duckdb.connect(str(world_path), read_only=True) as connection:
        sales = read_clean_sales(connection)

    assert result["n"] == 1
    assert result["details"]["duplicate_store_weeks"] == []
    assert result["details"]["missing_store_weeks"] == []
    assert result["details"]["conflicting_store_weeks"] == [{"store_id": STORE, "week": "2026-W02"}]
    assert sales["category"].tolist() == ["A", "B"]
    assert sales["value_rm"].sum() == 20


SHARED_FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "world_fixture.duckdb"


@pytest.mark.skipif(not SHARED_FIXTURE.is_file(), reason="The shared F-A fixture has not landed.")
def test_shared_fixture_duplicate_is_reported_and_repaired() -> None:
    original = SHARED_FIXTURE.read_bytes()
    result = data_check(SHARED_FIXTURE, call_id="shared-fixture-data-check")

    assert result["call_id"] == "shared-fixture-data-check"
    affected_weeks = result["details"]["duplicate_store_weeks"]
    assert len(affected_weeks) == 1
    assert result["details"]["conflicting_store_weeks"] == []
    record = affected_weeks[0]
    monday = date.fromisoformat(f"{record['week']}-1")
    with duckdb.connect(str(SHARED_FIXTURE), read_only=True) as connection:
        original_rows, original_categories = connection.execute(
            """
            SELECT count(*), count(DISTINCT category)
            FROM syn_sales
            WHERE store_id = ? AND week_start = ?
            """,
            [record["store_id"], monday],
        ).fetchone()
        cleaned_sales = read_clean_sales(connection)

    affected_rows = cleaned_sales.loc[
        cleaned_sales["store_id"].eq(record["store_id"])
        & cleaned_sales["week_start"].dt.date.eq(monday)
    ]
    assert original_categories > 1
    assert len(affected_rows) == affected_rows["category"].nunique() == original_categories
    assert record["removed_rows"] == original_rows - original_categories > 0
    assert SHARED_FIXTURE.read_bytes() == original
