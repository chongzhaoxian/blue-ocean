from datetime import datetime, timezone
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
    "online": "Trial a click-and-collect promotion and compare combined in-store and online sales with matched stores.",
    "stock": "Check shelf availability and trial a replenishment change in the affected categories.",
    "competition": "Check the rival’s offer and trial a focused response against matched stores.",
}


def load_investigations(paths: Iterable[Path], *, fixture: bool = False) -> dict:
    """Choose the latest validated, completed run per store."""
    stores = {}
    timestamps = {}
    errors = []
    for path in sorted(paths):
        try:
            records = [record.root for record in read_run(path)]
            header = records[0]
            result = next((record for record in reversed(records) if record.type == "store_result"), None)
            if result is None:
                continue
            if result.store_id != header.store_id:
                raise ValueError("The store result does not match the run header.")
            started_at = datetime.fromisoformat(header.started_at)
            if started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=timezone.utc)
            if header.store_id in timestamps and timestamps[header.store_id] >= started_at:
                continue

            sidecar = path.with_suffix(".summary.txt")
            summary = sidecar.read_text(encoding="utf-8").strip() if sidecar.is_file() else ""
            validate_replay_summary(path, summary)
            findings = {record.finding_id: record for record in records if record.type == "finding"}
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

            timestamps[header.store_id] = started_at
            stores[header.store_id] = {
                "title": title, "summary": summary or reason, "next_step": next_step, "verdicts": verdicts,
                "fixture": fixture, "run_id": header.run_id, "date": started_at.date().isoformat(),
            }
        except (KeyError, OSError, TypeError, ValueError) as error:
            errors.append({"file": path.name, "reason": str(error)})
    return {"stores": stores, "errors": errors}
