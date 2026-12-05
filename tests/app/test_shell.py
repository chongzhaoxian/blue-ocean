from pathlib import Path

import duckdb
import pytest
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[2]
CANNED_LOG = ROOT / "fixtures" / "run_canned.jsonl"
APP = ROOT / "app" / "main.py"


@pytest.fixture
def world(tmp_path: Path) -> Path:
    path = tmp_path / "world_fixture.duckdb"
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "CREATE TABLE syn_stores (store_id VARCHAR, name VARCHAR, area_type VARCHAR)"
        )
        connection.execute(
            "INSERT INTO syn_stores VALUES "
            "('S05', 'Store 05', 'suburban'), ('S01', 'Store 01', 'city centre')"
        )
    return path


def test_entry_point_starts() -> None:
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Scan"


def test_shell_lists_fixture_stores_and_displays_trace(world: Path) -> None:
    original_world = world.read_bytes()
    app = AppTest.from_string(
        f"from pathlib import Path\nfrom app.main import run_app\n"
        f"run_app(Path({str(world)!r}), Path({str(CANNED_LOG)!r}))",
        default_timeout=30,
    ).run()
    assert not app.exception
    assert app.dataframe[0].value.to_dict("records") == [
        {"Store": "Store 01", "Area type": "city centre"},
        {"Store": "Store 05", "Area type": "suburban"},
    ]
    assert world.read_bytes() == original_world
    assert "SYNTHETIC" in app.warning[0].value
    trace = app.sidebar.code[0].value
    assert '"type":"run"' in trace
    assert '"result":"accepted"' in trace
    assert '"result":"rejected"' in trace
    assert '"type":"test_card"' in trace

    pages = ["Scan", "Store", "Causes", "Next step", "Scorecard"]
    assert app.sidebar.radio[0].options == pages
    for page in pages[1:]:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception
        assert app.title[0].value == page
        assert "SYNTHETIC" in app.warning[0].value
        assert app.sidebar.code[0].value == trace


def test_canned_log_matches_shared_schemas() -> None:
    schemas = pytest.importorskip("schemas")
    if not hasattr(schemas, "RunLogLine"):
        pytest.skip("F-B run-log schema has not landed")

    for line in CANNED_LOG.read_text(encoding="utf-8").splitlines():
        schemas.RunLogLine.model_validate_json(line)


def test_entry_point_loads_committed_fixture_world() -> None:
    if not (ROOT / "fixtures" / "world_fixture.duckdb").is_file():
        pytest.skip("F-A fixture world has not landed")

    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "Store 05" in app.dataframe[0].value["Store"].to_list()
    assert '"type":"test_card"' in app.sidebar.code[0].value
