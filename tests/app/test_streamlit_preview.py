from pathlib import Path

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from app.sales_data import load_sales
from config import constants


def test_streamlit_embeds_the_existing_dashboard(monkeypatch, tmp_path):
    repo = Path(__file__).resolve().parents[2]
    monkeypatch.delenv("BO_SALES_DB", raising=False)
    monkeypatch.setattr(constants, "DATA_DIR", tmp_path)
    monkeypatch.chdir(tmp_path)
    app = AppTest.from_file(str(repo / "app" / "main.py")).run()

    assert not app.exception
    frames = app.get("iframe")
    assert len(frames) == 1
    html = frames[0].proto.srcdoc
    assert 'id="page"' in html
    assert "<style>" in html
    assert 'href="styles.css"' not in html
    assert "<script defer src=" not in html
    assert html.index("const preview =") < html.index("function storeOverview(")
    assert "Store findings" in html
    assert "Approve test plan" not in html


@pytest.fixture
def sales_world(tmp_path):
    world = tmp_path / "world_test.duckdb"
    with duckdb.connect(str(world)) as database:
        database.execute(
            """CREATE TABLE syn_stores (store_id VARCHAR, area_type VARCHAR,
                                      lat DOUBLE, lon DOUBLE, name VARCHAR,
                                      size_band VARCHAR, store_format VARCHAR, opened DATE);
            INSERT INTO syn_stores VALUES
                ('S01', 'city centre', 3.14, 101.69, 'Store 01', 'L', 'major mall', DATE '2023-01-14'),
                ('S05', 'suburban', 3.08, 101.60, 'Store 05', 'M', 'retail park', DATE '2023-03-11');
            CREATE TABLE syn_sales (store_id VARCHAR, week_start DATE,
                                    category VARCHAR, value_rm DECIMAL(12, 2));
            INSERT INTO syn_sales
            SELECT store_id, week_start, 'A',
                   CASE WHEN year(week_start) = 2025 THEN 100
                        WHEN store_id = 'S01' THEN 105 ELSE 94 END
            FROM syn_stores
            CROSS JOIN (
                SELECT * FROM generate_series(DATE '2025-10-06', DATE '2025-10-27', INTERVAL 7 DAY)
                UNION ALL
                SELECT * FROM generate_series(DATE '2026-10-05', DATE '2026-10-26', INTERVAL 7 DAY)
            ) AS weeks(week_start);
            INSERT INTO syn_sales VALUES ('S05', '2026-10-26', 'A', 94);"""
        )
    return world


def test_generated_sales_match_iso_weeks_and_remove_copies(sales_world):
    data = load_sales(sales_world)
    boundary, flagged = data["stores"]
    assert (boundary["current"], boundary["prior"], boundary["flagged"]) == (420, 400, False)
    assert (flagged["current"], flagged["prior"], flagged["flagged"]) == (376, 400, True)
    assert flagged["weeks"][-1] == {"week": 44, "current": 94, "prior": 100}
    assert (flagged["lat"], flagged["lon"]) == (3.08, 101.60)
    assert flagged["opened"] == "2023-03-11"
    assert data["weeks"][-1] == {"week": 44, "current": 199, "prior": 200}
    assert sum(week["current"] for week in data["weeks"]) == 796
    assert (flagged["name"], flagged["size_band"], flagged["store_format"]) == (
        "Store 05", "M", "retail park",
    )


def test_generated_world_reaches_the_dashboard(sales_world, monkeypatch):
    repo = Path(__file__).resolve().parents[2]
    monkeypatch.setenv("BO_SALES_DB", str(sales_world))
    app = AppTest.from_file(str(repo / "app" / "main.py")).run()

    assert not app.exception
    html = app.get("iframe")[0].proto.srcdoc
    assert '"kind": "generated"' in html
    assert '"current": 376' in html
    assert '"store_format": "retail park"' in html
    assert "const preview =" not in html


def test_missing_comparison_week_is_reported(sales_world):
    with duckdb.connect(str(sales_world)) as database:
        database.execute("DELETE FROM syn_sales WHERE week_start = '2025-10-06' AND store_id = 'S05'")
    with pytest.raises(ValueError, match="S05.*2025-W41"):
        load_sales(sales_world)


def test_map_can_use_store_master_when_the_world_omits_format(sales_world, tmp_path):
    roster = tmp_path / "syn_stores.csv"
    roster.write_text(
        "store_id,lat,lon,store_format,opened\n"
        "S01,3.14,101.69,major mall,2023-01-14\n"
        "S05,3.19,101.60,tier 2 mall,2023-03-11\n",
        encoding="utf-8",
    )
    with duckdb.connect(str(sales_world)) as database:
        database.execute("ALTER TABLE syn_stores DROP COLUMN store_format")
        database.execute("ALTER TABLE syn_stores DROP COLUMN opened")
    boundary, flagged = load_sales(sales_world, store_master=roster)["stores"]
    assert boundary["store_format"] == "major mall"
    assert flagged["store_format"] is None
    assert boundary["opened"] == "2023-01-14"
    assert flagged["opened"] is None


def test_calendar_events_are_loaded_into_streamlit(monkeypatch, tmp_path):
    from app.calendar_events import load_calendar

    csv_file = tmp_path / "calendar_events.csv"
    csv_file.write_text(
        "start_date,end_date,kind,name,source\n"
        "2026-12-25,2026-12-25,public_holiday,Christmas Day,bkpp_2026\n"
        "2026-12-05,2026-12-31,school_break,End-of-school-year break,moe_2026\n",
        encoding="utf-8",
    )
    result = load_calendar(csv_file)
    assert [event["kind"] for event in result["events"]] == ["school_break", "public_holiday"]
    assert result["events"][0]["end_date"] == "2026-12-31"

    monkeypatch.setattr("app.calendar_events.CALENDAR_FILE", csv_file)
    monkeypatch.delenv("BO_SALES_DB", raising=False)
    monkeypatch.setattr(constants, "DATA_DIR", tmp_path)
    repo = Path(__file__).resolve().parents[2]
    app = AppTest.from_file(str(repo / "app" / "main.py")).run()
    assert not app.exception
    html = app.get("iframe")[0].proto.srcdoc
    assert 'data-page="calendar"' not in html
    assert 'id="calendar-year"' in html
    assert 'const calendarData = ' in html
    assert "End-of-school-year break" in html
