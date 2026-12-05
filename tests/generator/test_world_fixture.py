"""Verify the F-A schema and the committed SYNTHETIC fixture."""

from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "generator/schema/world.sql"
FIXTURE = ROOT / "fixtures/world_fixture.duckdb"

COLUMNS = {
    "pub_places": "osm_id kind lat lon",
    "pub_cells": "cell_id lat lon population district income_index",
    "pub_calendar": "week_start iso_year iso_week holidays holiday_dates school_holiday",
    "asm_calendar": "week_start payday_in_week mega_sale",
    "syn_stores": "store_id name lat lon size_band area_type opened",
    "syn_competitors": "competitor_id name lat lon open_week",
    "syn_sales": "store_id week_start category units value_rm",
    "syn_online": "cell_id week_start orders value_rm",
    "syn_stock": "store_id week_start category out_of_stock_days",
    "syn_reviews": "review_id store_id review_date rating language text",
}


@pytest.fixture
def fixture_db() -> Iterator[duckdb.DuckDBPyConnection]:
    with duckdb.connect(str(FIXTURE), read_only=True) as connection:
        yield connection


def assert_columns(connection: duckdb.DuckDBPyConnection) -> None:
    tables = {name for (name,) in connection.execute("SHOW TABLES").fetchall()}
    assert tables == COLUMNS.keys()
    for table, columns in COLUMNS.items():
        metadata = connection.execute(f"PRAGMA table_info('{table}')").fetchall()
        assert [row[1] for row in metadata] == columns.split()


def test_schema_creates_world_tables() -> None:
    with duckdb.connect() as connection:
        connection.execute(SCHEMA.read_text())
        assert_columns(connection)
        assert not any(row[5] for row in connection.execute("PRAGMA table_info('syn_sales')").fetchall())


def test_committed_fixture_opens_read_only(fixture_db: duckdb.DuckDBPyConnection) -> None:
    assert_columns(fixture_db)
    for table in COLUMNS:
        assert fixture_db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] > 0
    with pytest.raises(duckdb.InvalidInputException, match="read-only"):
        fixture_db.execute("DELETE FROM syn_sales")
    assert fixture_db.execute("SELECT count(*) FROM syn_stores").fetchone() == (5,)
    assert fixture_db.execute("SELECT count(*) FROM pub_cells").fetchone() == (50,)
    assert fixture_db.execute("""
        SELECT count(*), min(isoyear(week_start) * 100 + week(week_start)),
               max(isoyear(week_start) * 100 + week(week_start)),
               bool_and(dayofweek(week_start) = 1)
        FROM pub_calendar
    """).fetchone() == (96, 202501, 202644, True)
    assert fixture_db.execute("""
        SELECT min(weeks), max(weeks), min(categories), max(categories)
        FROM (
            SELECT count(DISTINCT week_start) AS weeks, count(DISTINCT category) AS categories
            FROM syn_sales GROUP BY store_id
        )
    """).fetchone() == (96, 96, 2, 2)
    assert fixture_db.execute("""
        SELECT count(*) FROM duckdb_tables()
        WHERE schema_name = 'main' AND comment LIKE 'SYNTHETIC%'
    """).fetchone() == (len(COLUMNS),)


def test_fixture_has_one_exactly_duplicated_sales_week(fixture_db: duckdb.DuckDBPyConnection) -> None:
    assert fixture_db.execute("""
        WITH duplicate_categories AS (
            SELECT store_id, week_start, category, count(*) AS copies,
                   count(DISTINCT (units, value_rm)) AS distinct_values
            FROM syn_sales
            GROUP BY store_id, week_start, category
            HAVING count(*) > 1
        )
        SELECT store_id, strftime(week_start, '%G-W%V'), count(*),
               min(copies), max(copies), max(distinct_values)
        FROM duplicate_categories GROUP BY store_id, week_start
    """).fetchall() == [("S05", "2026-W30", 2, 2, 2, 1)]


def test_online_shift_offsets_the_store_decline(fixture_db: duckdb.DuckDBPyConnection) -> None:
    sales, online = fixture_db.execute("""
        WITH store_sales AS (
            SELECT isoyear(week_start) AS yr, sum(value_rm) AS amount
            FROM syn_sales WHERE store_id = 'S01' AND week(week_start) BETWEEN 30 AND 44
            GROUP BY yr
        ),
        nearby_online AS (
            SELECT isoyear(o.week_start) AS yr, sum(o.value_rm) AS amount
            FROM syn_online o
            WHERE cell_id LIKE 'S01-%' AND week(o.week_start) BETWEEN 30 AND 44
            GROUP BY yr
        )
        SELECT max(store_sales.amount) - min(store_sales.amount),
               max(nearby_online.amount) - min(nearby_online.amount)
        FROM store_sales JOIN nearby_online USING (yr)
        HAVING arg_max(store_sales.amount, yr) < arg_min(store_sales.amount, yr)
           AND arg_max(nearby_online.amount, yr) > arg_min(nearby_online.amount, yr)
    """).fetchone()
    assert online == pytest.approx(sales, rel=0.05)


def test_rival_opens_after_the_decline_without_a_second_step(
    fixture_db: duckdb.DuckDBPyConnection,
) -> None:
    before_decline, before_open, after_open = fixture_db.execute("""
        WITH weekly_sales AS (
            SELECT week_start, sum(value_rm) AS total
            FROM (SELECT DISTINCT * FROM syn_sales WHERE store_id = 'S05')
            GROUP BY week_start
        ),
        opening AS (
            SELECT strptime(open_week || '-1', '%G-W%V-%u')::DATE AS monday
            FROM syn_competitors WHERE name = 'Rival A'
        )
        SELECT avg(total) FILTER (WHERE week_start < monday - INTERVAL '16 weeks'),
               avg(total) FILTER (WHERE week_start >= monday - INTERVAL '6 weeks' AND week_start < monday),
               avg(total) FILTER (WHERE week_start >= monday)
        FROM weekly_sales CROSS JOIN opening
        WHERE isoyear(week_start) = isoyear(monday)
    """).fetchone()
    assert before_open < before_decline * 0.9
    assert after_open == pytest.approx(before_open, rel=0.02)
