"""Bind a public-facing DuckDB world to the live investigation pipeline."""

import argparse
import asyncio
from collections.abc import Sequence
from datetime import datetime, timezone
from functools import partial
from os import getenv
from pathlib import Path
from uuid import uuid4

import duckdb
from agents import Model
from dotenv import load_dotenv

from agent_team.analysts import run_analyst
from agent_team.coordinator import Investigation, run_investigation
from agent_team.reviewing import make_reviewer, make_revision_runner
from agent_team.run_log import RunLogWriter, call_logged_tool
from agent_team.summary import make_summary_agent, validate_replay_summary
from config.constants import AS_OF_WEEK, DATA_DIR, FIRST_WEEK, REVIEW_CONF
from replay.paths import investigation_path
from schemas import Finding
from tools.before_after import before_after
from tools.channel_split import channel_split
from tools.compare_with_peers import scan, summarize_gaps, weekly_gaps
from tools.data_check import data_check
from tools.nearby_competitors import nearby_competitors
from tools.stock_history import stock_history


def _compare(world: Path, *, store: str, window: dict[str, str], aligned: bool, call_id: str):
    start, end = window["start"], window["end"]
    if not FIRST_WEEK <= start <= end <= AS_OF_WEEK:
        raise ValueError("Peer comparison window must be within the world calendar")
    with duckdb.connect(str(world), read_only=True) as connection:
        estimate, low, high, n = summarize_gaps(
            weekly_gaps(connection, store, aligned=aligned), window, REVIEW_CONF
        )
    return {
        "call_id": call_id, "tool": "compare_with_peers",
        "inputs": {"store_id": store, "window": window, "aligned": aligned},
        "estimate": estimate, "low": low, "high": high, "n": n, "window": window,
        "details": {},
    }


def _reviews_unavailable(*, store: str, cause: str, call_id: str):
    return {
        "call_id": call_id, "tool": "search_reviews", "inputs": {"store": store, "cause": cause},
        "estimate": None, "low": None, "high": None, "n": 0, "window": None,
        "details": {"available": False, "reason": "Review search is unavailable."},
    }


def _analyst_adapter(tool):
    def call(*, store: str, **kwargs):
        return tool(store_id=store, **kwargs)
    return call


async def run_live(
    world_path: Path,
    store_id: str,
    *,
    seed: int,
    runs_dir: Path | None = None,
    run_id: str | None = None,
    model: str | Model | None = None,
    review_search=None,
) -> Investigation:
    """Run a live store investigation using an explicit world and seed."""
    world = investigation_path(Path(world_path))
    output = investigation_path(Path(runs_dir) if runs_dir is not None else DATA_DIR / "runs")
    reviewer_tools = {
        tool.__name__: partial(tool, world)
        for tool in (before_after, channel_split, nearby_competitors, stock_history)
    }
    tools = {name: _analyst_adapter(tool) for name, tool in reviewer_tools.items()}
    tools.update(compare_with_peers=partial(_compare, world),
                 search_reviews=review_search or _reviews_unavailable)

    def has_gap(writer: RunLogWriter) -> bool:
        evidence = call_logged_tool(writer, "coordinator", partial(scan, world))
        for row in evidence.details["stores"]:
            if row["store_id"] == store_id:
                return row["flagged"]
        raise ValueError("Store is absent from the selected world")

    async def analyst(cause, writer, store, adapters):
        if cause == "competition":
            directory = call_logged_tool(
                writer, "coordinator", reviewer_tools["nearby_competitors"], store_id=store
            )
            if not directory.details["competitors"]:
                return None
        return await run_analyst(cause, writer, store, adapters, model=model)

    def rank_accepted(findings: Sequence[Finding]) -> str:
        # Coordinator order breaks ties because the effect measures differ by cause.
        return findings[0].cause

    return await run_investigation(
        {
            "type": "run", "run_id": run_id or f"seed-{seed}-{store_id}-{uuid4().hex}",
            "store_id": store_id, "world": seed, "mode": "live",
            "started_at": datetime.now(timezone.utc).isoformat(),
        },
        has_gap=has_gap, data_check=partial(data_check, world),
        build_tools=lambda _: tools,
        analyst=analyst, reviewer=make_reviewer(
            reviewer_tools, revise=make_revision_runner(tools, model=model)
        ),
        summarize=make_summary_agent(model=model), runs_dir=output, rank_accepted=rank_accepted,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path)
    parser.add_argument("store")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--runs-dir", type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--model")
    args = parser.parse_args()
    credentials = (DATA_DIR / ".env").resolve()
    investigation_path(credentials.parent)
    load_dotenv(credentials)
    if not getenv("OPENAI_API_KEY"):
        parser.error("Set OPENAI_API_KEY in the configured data directory's .env file for live runs.")
    result = asyncio.run(run_live(
        args.world, args.store, seed=args.seed, runs_dir=args.runs_dir,
        run_id=args.run_id, model=args.model,
    ))
    validate_replay_summary(result.log_path, result.summary)
    summary_path = result.log_path.with_suffix(".summary.txt")
    investigation_path(summary_path)
    with summary_path.open("x", encoding="utf-8") as summary:
        summary.write(result.summary + "\n")
    print(result.log_path)


if __name__ == "__main__":
    main()
