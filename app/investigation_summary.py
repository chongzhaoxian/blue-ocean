import argparse
import json
from datetime import datetime, timezone
from hashlib import file_digest
from pathlib import Path
from typing import Iterable

from agent_team.summary import validate_replay_summary
from replay.reader import read_run


CAUSE_LABELS = {
    "online": "Shift to online",
    "stock": "Stockouts",
    "competition": "Competition",
}
CAUSE_ACTIONS = {
    "online": (
        "Hold off on promotions. Compare in-store and local online sales together against similar stores. "
        "If there’s still a shortfall, investigate what’s driving it."
    ),
    "stock": "Check shelf availability and trial a replenishment change in the affected categories.",
    "competition": "Check the rival’s offer and trial a focused response against matched stores.",
}


def _public_path(path: Path, suffix: str) -> Path:
    resolved = path.expanduser().resolve()
    if resolved.suffix != suffix or any(
        part.casefold() == "sealed" or part.casefold().startswith(".env")
        for part in resolved.parts
    ):
        raise ValueError(f"Select a public {suffix} file.")
    return resolved


def file_sha256(path: Path, suffix: str) -> str:
    with _public_path(path, suffix).open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def write_run_provenance(path: Path, world: Path) -> Path:
    """Record the world used by the runner after a completed investigation."""
    path = _public_path(path, ".jsonl")
    log_hash = file_sha256(path, ".jsonl")
    records = read_run(path)
    if records[-1].root.type != "store_result" or records[-1].root.store_id != records[0].root.store_id:
        raise ValueError("Select a completed investigation log for one store.")
    if log_hash != file_sha256(path, ".jsonl"):
        raise ValueError("The run log changed while reading it.")
    provenance = path.with_suffix(".provenance.json")
    document = {
        "source_log_sha256": log_hash,
        "world_sha256": file_sha256(world, ".duckdb"),
    }
    with provenance.open("x", encoding="utf-8") as output:
        json.dump(document, output, indent=2)
        output.write("\n")
    return provenance


def load_investigations(
    paths: Iterable[Path], *, world_sha256: str | None = None, fixture: bool = False,
) -> dict:
    """Choose the latest validated completed run for each store in the selected world."""
    stores = {}
    timestamps = {}
    errors = []
    peer_scan = None
    peer_scan_time = None
    for path in sorted(paths):
        try:
            path = _public_path(path, ".jsonl")
            log_hash = file_sha256(path, ".jsonl") if not fixture else None
            records = [record.root for record in read_run(path)]
            header = records[0]
            result = next((record for record in reversed(records) if record.type == "store_result"), None)
            if result is None:
                continue
            if not fixture:
                if world_sha256 is None:
                    raise ValueError("Reviewed runs require a selected DuckDB world.")
                binding = _public_path(path.with_suffix(".provenance.json"), ".json")
                if not binding.is_file():
                    raise ValueError("The run has no world provenance file.")
                provenance = json.loads(binding.read_text(encoding="utf-8"))
                if not isinstance(provenance, dict) or provenance.get("world_sha256") != world_sha256:
                    raise ValueError("The run belongs to a different sales world.")
                if provenance.get("source_log_sha256") != log_hash:
                    raise ValueError("The run log has changed since its provenance was recorded.")
            if result.store_id != header.store_id:
                raise ValueError("The store result does not match the run header.")
            started_at = datetime.fromisoformat(header.started_at)
            if started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=timezone.utc)
            if header.store_id in timestamps and timestamps[header.store_id] >= started_at:
                continue

            sidecar = path.with_suffix(".summary.txt")
            summary = _public_path(sidecar, ".txt").read_text(encoding="utf-8").strip() if sidecar.is_file() else ""
            validate_replay_summary(path, summary)
            if log_hash is not None and log_hash != file_sha256(path, ".jsonl"):
                raise ValueError("The run log has changed since its provenance was recorded.")
            findings = {record.finding_id: record for record in records if record.type == "finding"}
            calls = {}
            for record in records:
                if record.type == "tool_call":
                    if record.call_id in calls:
                        raise ValueError("The log repeats a tool call ID.")
                    calls[record.call_id] = record.model_dump(mode="json")
            verdicts = []
            for verdict in (record for record in records if record.type == "verdict"):
                finding = findings.get(verdict.finding_id)
                if finding is None or finding.store_id != header.store_id:
                    raise ValueError("A verdict refers to an unavailable finding for this store.")
                verdicts.append({
                    "cause": CAUSE_LABELS[finding.cause],
                    "result": verdict.result,
                    "reason": verdict.reason,
                    "rule": verdict.rule,
                    "finding_call_ids": finding.call_ids,
                    "call_ids": verdict.call_ids,
                })

            if result.result == "cause accepted":
                cause = result.top_cause
                title = f"Likely cause: {CAUSE_LABELS[cause].lower()}"
                reason = next((row["reason"] for row in verdicts if row["cause"] == CAUSE_LABELS[cause]
                               and row["result"] == "accepted"), None)
                if reason is None:
                    raise ValueError("The top cause has no accepted verdict.")
                next_step = CAUSE_ACTIONS[cause]
            elif result.result == "no gap":
                title = "No gap found"
                reason = "The store did not meet the investigation’s peer-gap threshold."
                next_step = "Continue normal monitoring and check again next reporting period."
            else:
                title = "Cause inconclusive"
                reason = "The scan found a gap, but the reviewer did not accept any proposed cause."
                next_step = "Collect more evidence before changing inventory, pricing, or promotions."

            cited = {call_id for row in verdicts for ids in ("finding_call_ids", "call_ids") for call_id in row[ids]}
            timestamps[header.store_id] = started_at
            stores[header.store_id] = {
                "title": title, "summary": summary or reason, "next_step": next_step, "verdicts": verdicts,
                "calls": {call_id: evidence for call_id, evidence in calls.items() if call_id in cited},
                "fixture": fixture, "run_id": header.run_id, "date": started_at.date().isoformat(),
            }
            if fixture or header.mode == "live":
                scan = next((call for call in calls.values() if call["tool"] == "scan"
                             and call["agent"] == "coordinator" and call["run_id"] == header.run_id), None)
                if scan is not None and (peer_scan_time is None or started_at > peer_scan_time):
                    peer_scan = scan | {"fixture": fixture}
                    peer_scan_time = started_at
        except (KeyError, OSError, TypeError, ValueError) as error:
            errors.append({"file": path.name, "reason": str(error)})
    result = {"stores": stores, "errors": errors}
    if peer_scan is not None:
        result["peer_scan"] = peer_scan
    return result



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record the verified world used for a completed run.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--world", type=Path, required=True, help="Exact DuckDB file the run used")
    args = parser.parse_args()
    try:
        provenance = write_run_provenance(args.run, args.world)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(provenance)
