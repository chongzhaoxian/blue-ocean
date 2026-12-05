import json
from pathlib import Path
from shutil import copyfile

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from app.investigation_summary import write_run_provenance
from app.sales_data import load_exports, load_sales
from config import constants


def test_streamlit_embeds_the_existing_dashboard(monkeypatch, tmp_path):
    repo = Path(__file__).resolve().parents[2]
    monkeypatch.delenv("BO_SALES_DB", raising=False)
    monkeypatch.setattr(constants, "DATA_DIR", tmp_path)
    monkeypatch.chdir(tmp_path)
    app = AppTest.from_file(str(repo / "app" / "main.py")).run()

    assert not app.exception
    assert not app.radio and not app.expander
    assert [tab.label for tab in app.tabs] == ["Weekly overview", "Sales, map & stores"]
    overview, details = app.tabs
    assert [heading.value for heading in overview.header] == [
        "Stores to focus on", "Key events and competitor news", "Ask the AI analyst",
    ]
    assert not overview.get("column")
    assert len(overview.chat_input) == 1
    frames = details.get("iframe")
    assert len(frames) == 1
    html = frames[0].proto.srcdoc
    assert 'id="page"' in html
    assert "<style>" in html
    assert 'href="styles.css"' not in html
    assert "<script defer src=" not in html
    assert "Business Intelligent Dashboard" in html
    assert '<span class="pill neutral">SYNTHETIC</span>' in html
    assert 'id="performance-week"' in html
    assert 'id="performance-month"' not in html
    assert 'data-page="score"' not in html
    assert 'id="performance-${name}"' in html
    assert 'id="review-language"' in html
    assert html.index("const preview =") < html.index("function storeOverview(")
    assert '<select id="findings-store">' in html
    assert 'id="findings-output"' in html
    assert 'multiSelect("store", "Stores"' not in html
    assert html.index('storePerformanceTable()}</div>') < html.index('${overviewFindingsFilter()}')
    assert "Store findings" in html
    assert 'id="next-action-title">Next step</h2>' in html
    assert "Approve test plan" not in html
    assert "Daily online sales and stockouts" not in html
    assert "In-store sales by category" not in html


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
    assert data["periods"][0]["ending"] == "2026-11-01"
    assert data["periods"][0]["prior"][-1] == "2025-10-27"
    assert flagged["history"]["2026-10-26"] == 9400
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



def test_generated_dashboard_requires_a_run_bound_to_the_selected_world(sales_world, monkeypatch, tmp_path):
    repo = Path(__file__).resolve().parents[2]
    runs = tmp_path / "runs"
    runs.mkdir()
    run = runs / "completed.jsonl"
    copyfile(repo / "replay" / "s05-demo-seed-fixture.jsonl", run)
    monkeypatch.setenv("BO_SALES_DB", str(sales_world))
    monkeypatch.setenv("BO_RUNS_DIR", str(runs))
    monkeypatch.delenv("BO_SALES_EXPORTS", raising=False)

    def findings():
        app = AppTest.from_file(str(repo / "app" / "main.py")).run()
        assert not app.exception
        html = app.get("iframe")[0].proto.srcdoc
        payload, _ = json.JSONDecoder().raw_decode(html.split("const investigationData = ", 1)[1])
        return payload

    assert not findings()["stores"]
    provenance = write_run_provenance(run, sales_world)
    with pytest.raises(FileExistsError):
        write_run_provenance(run, sales_world)
    accepted = findings()["stores"]["S05"]
    assert accepted["run_id"]
    assert accepted["calls"]
    assert all(verdict["call_ids"] for verdict in accepted["verdicts"])
    assert provenance.is_file()


def test_missing_comparison_week_is_reported(sales_world):
    with duckdb.connect(str(sales_world)) as database:
        database.execute("DELETE FROM syn_sales WHERE week_start = '2025-10-06' AND store_id = 'S05'")
    with pytest.raises(ValueError, match="S05.*2025-W41"):
        load_sales(sales_world)


def test_new_store_has_no_comparable_sales(sales_world):
    with duckdb.connect(str(sales_world)) as database:
        database.execute("UPDATE syn_stores SET opened = '2026-10-14' WHERE store_id = 'S05'")
        database.execute("DELETE FROM syn_sales WHERE store_id = 'S05' AND week_start < '2026-10-12'")
    new_store = load_sales(sales_world)["stores"][1]
    assert new_store["current"] == 282
    assert new_store["prior"] is None
    assert new_store["change"] is None
    assert new_store["flagged"] is None


def test_generator_csvs_and_evidence_reach_streamlit(tmp_path, monkeypatch):
    files = {
        "syn_stores.csv": (
            "store_id,area_type,lat,lon,name,opened,area_name\n"
            "S01,city centre,3.14,101.69,Store 01,2023-01-14,KLCC\n"
        ),
        "online/syn_delivery_cells.csv": "cell_id,lat,lon\nnear,3.14,101.69\nfar,4.14,102.69\n",
        "online/syn_online.csv": "cell_id,week_start,orders,value_rm\nnear,2026-10-26,12,120\nfar,2026-10-26,99,990\n",
        "stock/syn_stock.csv": "store_id,week_start,category,out_of_stock_days\nS01,2026-10-26,A,2\n",
        "competitors/syn_competitors.csv": "competitor_id,name,lat,lon,opening_date,category\nC01,Rival A,3.15,101.69,2026-07-11,Fashion\n",
        "reviews/syn_reviews.csv": "review_id,store_id,review_date,rating,language,text\nR01,S01,2026-10-25,2,en,Size unavailable\n",
        "asm_calendar_daily.csv": "date,payday,mega_sale\n2026-10-31,true,\n2026-10-10,false,10.10\n",
    }
    for relative, content in files.items():
        path = tmp_path / relative
        path.parent.mkdir(exist_ok=True)
        path.write_text(content, encoding="utf-8")
    dates = ["2025-10-06", "2025-10-13", "2025-10-20", "2025-10-27",
             "2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26"]
    (tmp_path / "syn_sales_daily.csv").write_text(
        "store_id,date,category,units,value_rm\n" + "".join(f"S01,{day},A,1,100\n" for day in dates),
        encoding="utf-8",
    )
    store = load_exports(tmp_path)["stores"][0]
    assert store["current"] == 400
    assert store["area_name"] == "KLCC"
    assert store["online"]["current_value"] == 120
    assert [cell["id"] for cell in store["online"]["cells"]] == ["near"]
    assert store["stockouts"] == [{"category": "A", "current": 2.0, "prior": 0.0}]
    assert store["competitors"][0]["open_week"] == "2026-W28"
    assert store["reviews"][0]["text"] == "Size unavailable"

    monkeypatch.setenv("BO_SALES_EXPORTS", str(tmp_path))
    monkeypatch.delenv("BO_SALES_DB", raising=False)
    repo = Path(__file__).resolve().parents[2]
    app = AppTest.from_file(str(repo / "app" / "main.py")).run()
    assert not app.exception
    html = app.get("iframe")[0].proto.srcdoc
    assert "Size unavailable" in html
    assert "Payday (assumed)" not in html
    assert "Mega-sale 10.10 (assumed)" not in html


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


def test_annual_calendar_is_not_embedded_in_streamlit(monkeypatch, tmp_path):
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
    assert 'id="calendar-year"' not in html
    assert "const calendarData = " not in html
    assert "End-of-school-year break" not in html


def test_rehearsal_rejects_a_report_for_another_world(tmp_path):
    from app.rehearsal import load_rehearsal

    (tmp_path / "manifest.json").write_text(json.dumps({"world_sha256": "original"}))
    with pytest.raises(ValueError, match="different sales world"):
        load_rehearsal(tmp_path, "different")


def test_rehearsal_overview_keeps_synthetic_badge_without_extra_banner(sales_world, monkeypatch, tmp_path):
    from app import rehearsal

    monkeypatch.setenv("BO_SALES_DB", str(sales_world))
    monkeypatch.setenv("BO_REHEARSAL_DIR", str(tmp_path))
    monkeypatch.setattr(rehearsal, "load_rehearsal",
                        lambda directory, world_hash: {"rehearsal": True, "stores": {}, "errors": []})
    app = AppTest.from_file(str(Path(__file__).resolve().parents[2] / "app" / "main.py")).run()

    assert not app.exception
    assert not app.info
    assert any("SYNTHETIC" in element.proto.body for element in app.get("html"))
