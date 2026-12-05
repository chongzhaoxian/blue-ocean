from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.investigation_summary import load_investigations
from config import constants


REPO = Path(__file__).resolve().parents[2]


def test_reads_reviewed_s05_outcome_and_next_step():
    bundle = load_investigations([REPO / "replay" / "s05-demo-seed-fixture.jsonl"], fixture=True)
    result = bundle["stores"]["S05"]
    assert result["title"] == "Cause inconclusive"
    assert "before the competitor opened" in result["summary"]
    assert "before changing" in result["next_step"]
    assert result["fixture"] is True
    assert any(verdict["rule"] == "competition.pre_event_level" for verdict in result["verdicts"])


def test_incomplete_run_is_not_a_store_finding():
    assert load_investigations([REPO / "replay" / "sample-b1.jsonl"]) == {"stores": {}, "errors": []}


def test_unsupported_sidecar_is_skipped(tmp_path):
    source = REPO / "replay" / "s05-demo-seed-fixture.jsonl"
    replay = tmp_path / source.name
    replay.write_bytes(source.read_bytes())
    replay.with_suffix(".summary.txt").write_text("Sales fell 9876543%.", encoding="utf-8")
    bundle = load_investigations([replay])
    assert not bundle["stores"]
    assert bundle["errors"]


def test_streamlit_includes_validated_replay_summary(monkeypatch, tmp_path):
    monkeypatch.delenv("BO_SALES_EXPORTS", raising=False)
    monkeypatch.delenv("BO_SALES_DB", raising=False)
    monkeypatch.delenv("BO_RUNS_DIR", raising=False)
    monkeypatch.setattr(constants, "DATA_DIR", tmp_path)
    app = AppTest.from_file(str(REPO / "app" / "main.py")).run()
    assert not app.exception
    html = app.get("iframe")[0].proto.srcdoc
    assert '"title": "Cause inconclusive"' in html
    assert '"fixture": true' in html
    assert 'id="next-action-email"' in html
    assert "Open email draft" in html
    assert "#153BB2" in html
