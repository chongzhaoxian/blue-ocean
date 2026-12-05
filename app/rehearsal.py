"""Read the deterministic reviewer proof for a labelled synthetic rehearsal."""

import json
from pathlib import Path

from app.investigation_summary import CAUSE_ACTIONS, CAUSE_LABELS
from replay.reader import read_run


def load_rehearsal(directory: Path, world_sha256: str) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["world_sha256"] != world_sha256:
        raise ValueError("The rehearsal report belongs to a different sales world.")
    proof = json.loads((directory / "verification.json").read_text(encoding="utf-8"))

    logs = {}
    scan = None
    for path in (directory / "deterministic-checks").glob("*.jsonl"):
        records = [row.root.model_dump(mode="json") for row in read_run(path)]
        header = records[0]
        if header["mode"] != "replay":
            raise ValueError("Rehearsal logs must use replay mode.")
        calls = {row["call_id"]: row for row in records if row["type"] == "tool_call"}
        logs[header["run_id"]] = (header, calls)
        candidate = calls.get(proof["scan_call_id"])
        if candidate and candidate["tool"] == "scan" and candidate["agent"] == "coordinator":
            scan = candidate

    if scan is None:
        raise ValueError("The logged rehearsal scan is missing.")
    flagged = {row["store_id"] for row in scan["details"]["stores"] if row["flagged"]}
    if flagged != set(proof["review_checks"]) or flagged != set(proof["flagged"]):
        raise ValueError("The rehearsal report does not match the flagged stores.")

    stores = {}
    for store_id, check in proof["review_checks"].items():
        calls = {}
        verdicts = []
        accepted = set()
        headers = []
        for cause, rows in check["verdict_checks"].items():
            for row in rows:
                header, evidence = logs[row["run_id"]]
                ids = row["call_ids"]
                if header["store_id"] != store_id or not ids or any(
                    call_id not in evidence or evidence[call_id]["agent"] != "reviewer"
                    for call_id in ids
                ):
                    raise ValueError("The rehearsal verdict is missing matching reviewer evidence.")
                headers.append(header)
                calls.update({call_id: evidence[call_id] for call_id in ids})
                verdicts.append({"cause": CAUSE_LABELS[cause], "result": row["result"],
                                 "reason": row["reason"], "rule": row["rule"],
                                 "call_ids": ids, "finding_call_ids": []})
                if row["result"] == "accepted":
                    accepted.add(cause)
        if not headers or len(accepted) > 1 or accepted != set(check["supported_causes"]):
            raise ValueError("The rehearsal verdicts do not match the reported outcome.")
        header = headers[0]
        cause = next(iter(accepted), None)
        if cause:
            title = f"Likely cause: {CAUSE_LABELS[cause].lower()}"
            reason = next(row["reason"] for row in verdicts if row["result"] == "accepted")
            action = CAUSE_ACTIONS[cause]
        else:
            title = "Cause inconclusive"
            reason = "The scan found a gap, but no cause passed the reviewer checks."
            action = "Collect more evidence before changing inventory, pricing, or promotions."
        stores[store_id] = {
            "title": title, "summary": reason, "next_step": action, "verdicts": verdicts,
            "calls": calls, "fixture": False, "rehearsal": True, "run_id": header["run_id"],
            "date": header["started_at"][:10],
        }
    return {"stores": stores, "peer_scan": scan | {"fixture": False}, "errors": [], "rehearsal": True}
