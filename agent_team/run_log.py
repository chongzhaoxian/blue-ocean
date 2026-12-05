"""Write flat, schema-validated records for one investigation run."""

import re
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any, Callable, Mapping
from uuid import uuid4

from config.constants import DATA_DIR
from replay.paths import investigation_path
from schemas import RunLogLine, ToolEnvelope


class RunLogWriter:
    """Create one log with exclusive ownership of its run ID."""

    def __init__(self, header: Mapping[str, Any], *, runs_dir: Path | None = None):
        line = RunLogLine.model_validate(dict(header))
        if line.root.type != "run":
            raise ValueError("the first record must be a run header")
        self._run_id = line.root.run_id
        self._logged_tool_calls: set[str] = set()
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]+", self._run_id)
            or PureWindowsPath(self._run_id + ".jsonl").is_reserved()
        ):
            raise ValueError("run_id must be a safe filename stem")
        directory = DATA_DIR / "runs" if runs_dir is None else Path(runs_dir)
        directory = investigation_path(directory)
        self.path = directory / (self._run_id + ".jsonl")
        investigation_path(self.path)
        directory.mkdir(parents=True, exist_ok=True)
        self._stream = self.path.open("x", encoding="utf-8", newline="\n")
        try:
            self._write(line)
        except BaseException:
            self.close()
            raise

    @property
    def run_id(self) -> str:
        return self._run_id

    def _write(self, line: RunLogLine) -> None:
        self._stream.write(line.model_dump_json() + "\n")
        self._stream.flush()

    def append(self, record: Mapping[str, Any]) -> RunLogLine:
        """Validate and append a record, returning its parsed representation."""
        line = RunLogLine.model_validate(dict(record))
        if line.root.type == "run":
            raise ValueError("a run header is only allowed on the first line")
        if line.root.run_id != self.run_id:
            raise ValueError("record run_id does not match the log header")
        record = line.root
        if record.type in {"finding", "verdict"} and not self._logged_tool_calls.issuperset(record.call_ids):
            raise ValueError("record references an unlogged tool call")
        self._write(line)
        if record.type == "tool_call":
            self._logged_tool_calls.add(record.call_id)
        return line

    def close(self) -> None:
        self._stream.close()

    def __enter__(self) -> "RunLogWriter":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def call_logged_tool(
    writer: RunLogWriter,
    agent: str,
    tool: Callable[..., ToolEnvelope | Mapping[str, Any]],
    /,
    **kwargs: Any,
) -> ToolEnvelope:
    """Invoke a tool with a new call ID, log its envelope and return it."""
    call_id = uuid4().hex
    result = tool(call_id=call_id, **kwargs)
    payload = result.model_dump() if isinstance(result, ToolEnvelope) else dict(result)
    evidence = ToolEnvelope.model_validate(payload)
    if evidence.call_id != call_id:
        raise ValueError("tool result does not match its assigned call_id")
    writer.append({
        **evidence.model_dump(),
        "type": "tool_call",
        "run_id": writer.run_id,
        "agent": agent,
        "at": datetime.now(timezone.utc).isoformat(),
    })
    return evidence
