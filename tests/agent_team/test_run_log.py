import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from agent_team.run_log import RunLogWriter, call_logged_tool
from replay.reader import ReplayError, read_run


HEADER = {
    "type": "run", "run_id": "demo", "world": 1, "store_id": "target",
    "mode": "replay", "started_at": "2025-02-23T12:00:00Z",
}
RESULT = {
    "type": "store_result", "run_id": "demo", "store_id": "target",
    "result": "no gap", "top_cause": None,
}


def test_round_trip(tmp_path):
    with RunLogWriter(HEADER, runs_dir=tmp_path) as writer:
        writer.append(RESULT)
    assert writer.path == tmp_path / "demo.jsonl"
    assert [line.model_dump() for line in read_run(writer.path)] == [HEADER, RESULT]


def test_invalid_records_do_not_change_log(tmp_path):
    with RunLogWriter(HEADER, runs_dir=tmp_path) as writer:
        with pytest.raises(ValidationError):
            writer.append({**RESULT, "top_cause": "online"})
        with pytest.raises(ValueError, match="run_id"):
            writer.append({**RESULT, "run_id": "other"})
        with pytest.raises(ValueError, match="header"):
            writer.append(HEADER)
    assert [line.model_dump() for line in read_run(writer.path)] == [HEADER]


def test_concurrent_runs_are_isolated(tmp_path):
    def write(run_id):
        with RunLogWriter({**HEADER, "run_id": run_id}, runs_dir=tmp_path) as writer:
            writer.append({**RESULT, "run_id": run_id})
        return writer.path

    with ThreadPoolExecutor(max_workers=2) as pool:
        paths = list(pool.map(write, ["one", "two"]))
    for path in paths:
        assert [line.root.run_id for line in read_run(path)] == [path.stem] * 2


@pytest.mark.parametrize(("lines", "line_no", "message"), [
    ([], 1, "header"),
    ([RESULT], 1, "header"),
    ([HEADER, HEADER], 2, "header"),
    ([HEADER, {**RESULT, "run_id": "other"}], 2, "run_id"),
    ([HEADER, "malformed"], 2, "validation"),
])
def test_reader_identifies_bad_line(tmp_path, lines, line_no, message):
    path = tmp_path / "bad.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    with pytest.raises(ReplayError, match=rf"bad\.jsonl:{line_no}:.*{message}"):
        read_run(path)


def test_wrapper_logs_and_returns_evidence(tmp_path):
    def data_check(*, store_id, call_id):
        return {
            "call_id": call_id, "tool": "data_check", "inputs": {"store_id": store_id},
            "estimate": None, "low": None, "high": None, "n": 0, "window": None,
            "details": {"repaired": ["duplicate week"]},
        }

    with RunLogWriter(HEADER, runs_dir=tmp_path) as writer:
        first = call_logged_tool(writer, "data_check", data_check, store_id="target")
        second = call_logged_tool(writer, "data_check", data_check, store_id="target")
    assert first.call_id != second.call_id
    line = read_run(writer.path)[1].model_dump()
    assert line.pop("type") == "tool_call"
    assert line.pop("run_id") == "demo"
    assert line.pop("agent") == "data_check"
    assert line.pop("at")
    assert line == first.model_dump()


def test_writer_refuses_unsafe_or_duplicate_run_id(tmp_path):
    with pytest.raises(ValueError, match="run_id"):
        RunLogWriter({**HEADER, "run_id": "../escape"}, runs_dir=tmp_path)
    with RunLogWriter(HEADER, runs_dir=tmp_path) as writer:
        with pytest.raises(FileExistsError):
            RunLogWriter(HEADER, runs_dir=tmp_path)
    assert len(read_run(writer.path)) == 1


def test_writer_rejects_verdict_with_unlogged_evidence(tmp_path):
    with RunLogWriter(HEADER, runs_dir=tmp_path) as writer:
        with pytest.raises(ValueError, match="unlogged tool call"):
            writer.append({
                "type": "verdict", "run_id": writer.run_id, "finding_id": "finding",
                "result": "rejected", "rule": "competition.pre_event_level",
                "reason": "The reviewer cited a missing call.",
                "call_ids": ["not-recorded"], "sent_back": False,
            })
    assert [line.model_dump() for line in read_run(writer.path)] == [HEADER]


def test_wrapper_rejects_evidence_for_a_different_call(tmp_path):
    def tool(*, call_id):
        return {
            "call_id": "not-the-assigned-id", "tool": "data_check", "inputs": {},
            "estimate": None, "low": None, "high": None, "n": 0, "window": None,
            "details": {},
        }

    with RunLogWriter(HEADER, runs_dir=tmp_path) as writer:
        with pytest.raises(ValueError, match="assigned call_id"):
            call_logged_tool(writer, "data_check", tool)
    assert [line.model_dump() for line in read_run(writer.path)] == [HEADER]
