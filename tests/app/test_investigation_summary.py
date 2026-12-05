import json
from hashlib import sha256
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
    competition = next(verdict for verdict in result["verdicts"] if verdict["rule"] == "competition.pre_event_level")
    assert competition["finding_call_ids"]
    assert competition["call_ids"]
    for call_id in (*competition["finding_call_ids"], *competition["call_ids"]):
        assert result["calls"][call_id]["call_id"] == call_id
        assert result["calls"][call_id]["run_id"] == result["run_id"]


def test_incomplete_run_is_not_a_store_finding():
    assert load_investigations([REPO / "replay" / "sample-b1.jsonl"]) == {"stores": {}, "errors": []}


def _copy_run(directory, run_id, world, started_at, *, bind=True):
    run = directory / f"{run_id}.jsonl"
    source = REPO / "replay" / "s05-demo-seed-fixture.jsonl"
    records = [json.loads(line) for line in source.read_text().splitlines()]
    for record in records:
        record["run_id"] = run_id
    records[0]["started_at"] = started_at
    records[0]["mode"] = "live"
    run.write_text("".join(json.dumps(record) + "\n" for record in records))
    if bind:
        run.with_suffix(".provenance.json").write_text(json.dumps({
            "world_sha256": world,
            "source_log_sha256": sha256(run.read_bytes()).hexdigest(),
        }))
    return run


def test_newer_run_from_different_world_cannot_supply_findings(tmp_path):
    selected = sha256(b"selected database").hexdigest()
    other = sha256(b"different database with the same seed").hexdigest()
    matching = _copy_run(tmp_path, "matching", selected, "2026-12-05T06:00:00Z")
    mismatched = _copy_run(tmp_path, "mismatched", other, "2026-12-05T07:00:00Z")
    unbound = _copy_run(tmp_path, "unbound", selected, "2026-12-05T08:00:00Z", bind=False)

    bundle = load_investigations([matching, mismatched, unbound], world_sha256=selected)

    assert bundle["stores"]["S05"]["run_id"] == "matching"
    assert bundle["peer_scan"]["run_id"] == "matching"
    assert bundle["peer_scan"]["tool"] == "scan"
    assert bundle["peer_scan"]["agent"] == "coordinator"
    assert {row["file"] for row in bundle["errors"]} == {mismatched.name, unbound.name}
    assert not load_investigations([matching])["stores"]


def test_invalidated_log_binding_is_skipped(tmp_path):
    selected = sha256(b"selected database").hexdigest()
    replay = _copy_run(tmp_path, "changed", selected, "2026-12-05T06:00:00Z")
    replay.write_bytes(replay.read_bytes().replace(b"T06:00:00Z", b"T07:00:00Z"))

    bundle = load_investigations([replay], world_sha256=selected)

    assert not bundle["stores"]
    assert "peer_scan" not in bundle
    assert "log has changed" in bundle["errors"][0]["reason"]


def test_unsupported_sidecar_is_skipped(tmp_path):
    selected = sha256(b"selected database").hexdigest()
    replay = _copy_run(tmp_path, "bad-summary", selected, "2026-12-05T06:00:00Z")
    replay.with_suffix(".summary.txt").write_text("Sales fell 9876543%.", encoding="utf-8")
    bundle = load_investigations([replay], world_sha256=selected)
    assert not bundle["stores"]
    assert "unsupported numeric" in bundle["errors"][0]["reason"]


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


def test_online_shift_next_step_explains_when_to_intervene():
    from app.investigation_summary import CAUSE_ACTIONS

    action = CAUSE_ACTIONS["online"]
    assert "in-store and local online sales together" in action
    assert "If there’s still a shortfall" in action
    assert "Hold off on promotions" in action
