"""Read a saved investigation without calling agents or tools."""

from pathlib import Path

from pydantic import ValidationError

from replay.paths import investigation_path
from schemas import RunLogLine


class ReplayError(ValueError):
    """The log does not conform to the replay contract."""


def read_run(path: str | Path) -> list[RunLogLine]:
    """Return validated flat log records in file order."""
    path = investigation_path(Path(path))
    records: list[RunLogLine] = []
    with path.open("rb") as stream:
        for number, raw_line in enumerate(stream, start=1):
            try:
                line = RunLogLine.model_validate_json(raw_line)
            except ValidationError as exc:
                raise ReplayError(f"{path}:{number}: record validation failed: {exc}") from exc

            if not records:
                if line.root.type != "run":
                    raise ReplayError(f"{path}:{number}: expected a run header")
            elif line.root.type == "run":
                raise ReplayError(f"{path}:{number}: unexpected second run header")
            elif line.root.run_id != records[0].root.run_id:
                raise ReplayError(f"{path}:{number}: run_id does not match the header")
            records.append(line)
    if not records:
        raise ReplayError(f"{path}:1: missing run header")
    return records
