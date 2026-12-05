import asyncio
from pathlib import Path

from agent_team.summary import validate_replay_summary
from config.constants import SEEDS
from replay.fallback import investigate
from replay.reader import read_run


ROOT = Path(__file__).resolve().parents[2]


def test_offline_fallback_runs_against_committed_fixture(tmp_path):
    result = asyncio.run(investigate(
        ROOT / "fixtures/world_fixture.duckdb", SEEDS["demo"], "S05", tmp_path,
    ))

    records = [line.root for line in read_run(result.log_path)]
    assert records[0].mode == "replay"
    assert {record.type for record in records} >= {
        "run", "tool_call", "finding", "verdict", "store_result",
    }
    assert any(record.type == "verdict" and record.rule == "competition.pre_event_level"
               for record in records)
    summary = result.log_path.with_suffix(".summary.txt").read_text(encoding="utf-8")
    assert summary.strip() == result.summary
    validate_replay_summary(result.log_path, summary)


def test_saved_demo_and_judge_replays_have_valid_summaries():
    directory = ROOT / "replay/b6-fallback"
    expected = {f"fallback-{SEEDS['demo']}-{store}" for store in ("S05", "S07", "S08")}
    expected.update(f"fallback-{seed}-S20" for seed in SEEDS["judge"])
    assert expected <= {path.stem for path in directory.glob("*.jsonl")}

    for stem in sorted(expected):
        log = directory / f"{stem}.jsonl"
        assert read_run(log)[0].root.mode == "replay"
        validate_replay_summary(log, (directory / f"{stem}.summary.txt").read_text(encoding="utf-8"))
